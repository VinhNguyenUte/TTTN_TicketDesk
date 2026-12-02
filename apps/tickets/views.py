from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    TemplateView,
    UpdateView,
)

from apps.accounts.models import User
from apps.tickets.services import (
    TicketClosedError,
    assign_ticket,
    invalidate_dashboard_stats,
)
from apps.tickets.tasks import notify_status_changed

from .models import Attachment, Category, Comment, Priority, Ticket, TicketHistory


class TicketQuerysetMixin:
    def get_queryset(self):
        qs = Ticket.objects.select_related(
            "category", "priority", "assigned_to", "customer"
        )
        if self.request.user.role == User.Role.CUSTOMER:
            qs = qs.filter(customer=self.request.user)
        return qs


class TicketListView(LoginRequiredMixin, TicketQuerysetMixin, ListView):
    model = Ticket
    paginate_by = 20
    context_object_name = "ticket_list"

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user

        # Lọc theo tab vai trò
        default_tab = "mine" if user.role == User.Role.CUSTOMER else "all"
        tab = self.request.GET.get("tab", default_tab)
        if tab == "mine":
            qs = qs.filter(customer=user)
        elif tab == "assigned" and user.role != User.Role.CUSTOMER:
            qs = qs.filter(assigned_to=user)
        elif tab == "unassigned" and user.role != User.Role.CUSTOMER:
            qs = qs.filter(assigned_to__isnull=True)

        # Tìm kiếm theo mã ticket hoặc tiêu đề / mô tả / người yêu cầu
        if q := self.request.GET.get("q", "").strip():
            clean_id = q.upper().replace("TD-", "").replace("#", "")
            q_filter = (
                Q(title__icontains=q)
                | Q(description__icontains=q)
                | Q(customer__username__icontains=q)
            )
            if clean_id.isdigit():
                q_filter |= Q(pk=int(clean_id))
            qs = qs.filter(q_filter)

        # Lọc theo dropdown
        if status_val := self.request.GET.get("status"):
            qs = qs.filter(status=status_val)
        if priority_id := self.request.GET.get("priority"):
            qs = qs.filter(priority_id=priority_id)
        if category_id := self.request.GET.get("category"):
            qs = qs.filter(category_id=category_id)
        if assigned_to := self.request.GET.get("assigned_to"):
            if assigned_to == "unassigned":
                qs = qs.filter(assigned_to__isnull=True)
            else:
                qs = qs.filter(assigned_to_id=assigned_to)

        return qs

    def get_template_names(self):
        if self.request.headers.get("HX-Request"):
            return ["tickets/_table.html"]
        return ["tickets/ticket_list.html"]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        default_tab = "mine" if user.role == User.Role.CUSTOMER else "all"
        context["current_tab"] = self.request.GET.get("tab", default_tab)
        context["status_choices"] = Ticket.Status.choices
        context["categories"] = Category.objects.all().order_by("name")
        context["priorities"] = Priority.objects.all().order_by("level_weight")
        context["agents"] = User.objects.filter(
            role__in=[User.Role.AGENT, User.Role.MANAGER], is_active=True
        ).order_by("username")
        context["now"] = timezone.now()
        context["warning_threshold"] = context["now"] + timedelta(hours=1)
        return context


class TicketDetailView(LoginRequiredMixin, TicketQuerysetMixin, DetailView):
    model = Ticket
    context_object_name = "ticket"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        comments = self.object.comments.select_related("user").prefetch_related(
            "attachments"
        )
        if self.request.user.role == User.Role.CUSTOMER:
            comments = comments.filter(is_internal=False)
        context["comments"] = comments
        context["attachments"] = self.object.attachments.filter(comment__isnull=True)
        context["histories"] = self.object.histories.select_related("user")[:15]
        context["status_choices"] = Ticket.Status.choices
        context["agents"] = User.objects.filter(
            role__in=[User.Role.AGENT, User.Role.MANAGER], is_active=True
        ).order_by("username")
        context["now"] = timezone.now()
        context["warning_threshold"] = context["now"] + timedelta(hours=1)
        return context


class TicketStatusHTMXView(LoginRequiredMixin, View):
    """Đổi trạng thái ticket không tải lại trang bằng HTMX."""

    def post(self, request, pk):
        ticket = get_object_or_404(Ticket, pk=pk)
        if request.user.role == User.Role.CUSTOMER:
            messages.error(request, "Bạn không có quyền đổi trạng thái ticket.")
            return redirect("tickets:detail", pk=ticket.pk)

        new_status = request.POST.get("status")
        valid_statuses = {choice[0] for choice in Ticket.Status.choices}
        workflow_msg = None

        if new_status in valid_statuses and new_status != ticket.status:
            old_status = ticket.status
            ticket.status = new_status
            ticket.save()
            invalidate_dashboard_stats()
            TicketHistory.objects.create(
                ticket=ticket,
                user=request.user,
                action="Đổi trạng thái",
                old_value=old_status,
                new_value=new_status,
            )
            transaction.on_commit(lambda: notify_status_changed.delay(ticket.pk))
            workflow_msg = f"Đã cập nhật trạng thái sang {ticket.get_status_display()}."
        else:
            workflow_msg = "Trạng thái không thay đổi."

        if request.headers.get("HX-Request"):
            agents = User.objects.filter(
                role__in=[User.Role.AGENT, User.Role.MANAGER], is_active=True
            ).order_by("username")
            return render(
                request,
                "tickets/_detail_workflow.html",
                {
                    "ticket": ticket,
                    "status_choices": Ticket.Status.choices,
                    "agents": agents,
                    "workflow_msg": workflow_msg,
                },
            )
        messages.success(request, workflow_msg)
        return redirect("tickets:detail", pk=ticket.pk)


class TicketAssignHTMXView(LoginRequiredMixin, View):
    """Phân công / chuyển người xử lý bằng HTMX."""

    def post(self, request, pk):
        ticket = get_object_or_404(Ticket, pk=pk)
        if request.user.role == User.Role.CUSTOMER:
            messages.error(request, "Bạn không có quyền phân công ticket.")
            return redirect("tickets:detail", pk=ticket.pk)

        agent_id = request.POST.get("assigned_to")
        workflow_msg = None
        if agent_id:
            agent = get_object_or_404(
                User,
                pk=agent_id,
                role__in=[User.Role.AGENT, User.Role.MANAGER],
                is_active=True,
            )
            try:
                ticket = assign_ticket(ticket.pk, agent)
                TicketHistory.objects.create(
                    ticket=ticket,
                    user=request.user,
                    action="Phân công ticket",
                    new_value=f"Gán cho: {agent.username}",
                )
                workflow_msg = f"Đã giao ticket cho {agent.username}."
            except TicketClosedError as exc:
                workflow_msg = str(exc)

        if request.headers.get("HX-Request"):
            agents = User.objects.filter(
                role__in=[User.Role.AGENT, User.Role.MANAGER], is_active=True
            ).order_by("username")
            return render(
                request,
                "tickets/_detail_workflow.html",
                {
                    "ticket": ticket,
                    "status_choices": Ticket.Status.choices,
                    "agents": agents,
                    "workflow_msg": workflow_msg,
                },
            )
        if workflow_msg:
            messages.success(request, workflow_msg)
        return redirect("tickets:detail", pk=ticket.pk)


class TicketCreateView(LoginRequiredMixin, CreateView):
    model = Ticket
    fields = ("title", "description", "category", "priority", "due_date")
    success_url = reverse_lazy("tickets:list")

    def form_valid(self, form):
        form.instance.customer = self.request.user
        response = super().form_valid(form)
        for f in self.request.FILES.getlist("attachments"):
            Attachment.objects.create(
                ticket=self.object, uploaded_by=self.request.user, file=f
            )
        invalidate_dashboard_stats()
        TicketHistory.objects.create(
            ticket=self.object,
            user=self.request.user,
            action="Tạo ticket mới",
            new_value=f"Tiêu đề: {self.object.title}",
        )
        messages.success(self.request, f"Đã tạo ticket #{self.object.pk} thành công.")
        return response


class TicketUpdateView(LoginRequiredMixin, TicketQuerysetMixin, UpdateView):
    model = Ticket
    success_url = reverse_lazy("tickets:list")

    def get_fields(self):
        if self.request.user.role == User.Role.CUSTOMER:
            return ["title", "description", "category", "priority"]
        return [
            "title",
            "description",
            "category",
            "priority",
            "status",
            "assigned_to",
            "due_date",
        ]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.role == User.Role.CUSTOMER:
            qs = qs.filter(status=Ticket.Status.NEW)
        return qs

    def form_valid(self, form):
        old_status = Ticket.objects.get(pk=self.object.pk).status
        response = super().form_valid(form)
        invalidate_dashboard_stats()
        if old_status != self.object.status:
            TicketHistory.objects.create(
                ticket=self.object,
                user=self.request.user,
                action="Đổi trạng thái",
                old_value=old_status,
                new_value=self.object.status,
            )
        messages.success(self.request, f"Đã cập nhật ticket #{self.object.pk}.")
        return response


class TicketDeleteView(LoginRequiredMixin, TicketQuerysetMixin, DeleteView):
    model = Ticket
    success_url = reverse_lazy("tickets:list")

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.role == User.Role.CUSTOMER:
            qs = qs.filter(status=Ticket.Status.NEW)
        return qs


class CommentCreateView(LoginRequiredMixin, View):
    def post(self, request, pk):
        ticket = get_object_or_404(Ticket, pk=pk)
        content = request.POST.get("content", "").strip()
        is_internal = (
            request.POST.get("is_internal") == "on"
            and request.user.role != User.Role.CUSTOMER
        )

        if content:
            comment = Comment.objects.create(
                ticket=ticket,
                user=request.user,
                content=content,
                is_internal=is_internal,
            )
            file = request.FILES.get("attachment")
            if file:
                Attachment.objects.create(
                    ticket=ticket, comment=comment, uploaded_by=request.user, file=file
                )
            TicketHistory.objects.create(
                ticket=ticket,
                user=request.user,
                action="Thêm bình luận" + (" (Nội bộ)" if is_internal else ""),
            )
            messages.success(request, "Đã gửi phản hồi thành công.")
        return redirect("tickets:detail", pk=ticket.pk)


class TicketStatsView(LoginRequiredMixin, TemplateView):
    template_name = "tickets/statistics.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        qs = Ticket.objects.all()
        date_from = self.request.GET.get("date_from")
        date_to = self.request.GET.get("date_to")
        if date_from:
            qs = qs.filter(created_at__date__gte=date_from)
        if date_to:
            qs = qs.filter(created_at__date__lte=date_to)

        # 1. Thống kê theo trạng thái (status)
        status_counts_raw = (
            qs.values("status").annotate(total=Count("id")).order_by("status")
        )
        status_dict = {item["status"]: item["total"] for item in status_counts_raw}
        status_stats = []
        for choice_val, choice_label in Ticket.Status.choices:
            status_stats.append(
                {
                    "value": choice_val,
                    "label": choice_label,
                    "count": status_dict.get(choice_val, 0),
                }
            )
        context["status_stats"] = status_stats

        # 2. Tổng quan KPI
        summary = qs.aggregate(
            total_tickets=Count("id"),
            open_tickets=Count("id", filter=~Q(status=Ticket.Status.CLOSED)),
            resolved_tickets=Count(
                "id",
                filter=Q(status__in=[Ticket.Status.RESOLVED, Ticket.Status.CLOSED]),
            ),
        )
        total = summary["total_tickets"] or 0
        resolved = summary["resolved_tickets"] or 0
        context["total_tickets"] = total
        context["open_tickets"] = summary["open_tickets"] or 0
        context["resolved_tickets"] = resolved
        context["resolution_rate"] = (
            round((resolved / total * 100), 1) if total > 0 else 0
        )

        # 3. Thống kê theo người xử lý (Agent)
        agents = (
            User.objects.filter(role=User.Role.AGENT)
            .annotate(
                total_assigned=Count("assigned_tickets"),
                open_count=Count(
                    "assigned_tickets",
                    filter=~Q(assigned_tickets__status=Ticket.Status.CLOSED),
                ),
                closed_count=Count(
                    "assigned_tickets",
                    filter=Q(assigned_tickets__status=Ticket.Status.CLOSED),
                ),
            )
            .order_by("-open_count", "-total_assigned")
        )
        context["agent_stats"] = agents

        # 4. Thống kê theo danh mục (Category)
        context["category_stats"] = Category.objects.annotate(
            ticket_count=Count("tickets")
        ).order_by("-ticket_count")

        # 5. Cảnh báo SLA (Nguy cơ hoặc đã quá hạn)
        now = timezone.now()
        warning_window = now + timedelta(hours=24)
        sla_qs = (
            Ticket.objects.select_related("assigned_to", "priority")
            .filter(
                ~Q(status__in=[Ticket.Status.RESOLVED, Ticket.Status.CLOSED]),
                due_date__isnull=False,
                due_date__lte=warning_window,
            )
            .order_by("due_date")
        )
        context["sla_warning_count"] = sla_qs.count()
        context["sla_warnings"] = sla_qs[:5]
        context["now"] = now

        # 6. Danh sách tài khoản (chỉ dành cho Quản lý)
        if self.request.user.role == User.Role.MANAGER:
            context["users_list"] = User.objects.all().order_by("id")[:20]
            context["role_choices"] = User.Role.choices

        return context
