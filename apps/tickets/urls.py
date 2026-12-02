from django.urls import path

from . import views

app_name = "tickets"

urlpatterns = [
    path("", views.TicketListView.as_view(), name="list"),
    path("stats/", views.TicketStatsView.as_view(), name="stats"),
    path("new/", views.TicketCreateView.as_view(), name="create"),
    path("<int:pk>/", views.TicketDetailView.as_view(), name="detail"),
    path("<int:pk>/edit/", views.TicketUpdateView.as_view(), name="update"),
    path("<int:pk>/delete/", views.TicketDeleteView.as_view(), name="delete"),
    path("<int:pk>/comment/", views.CommentCreateView.as_view(), name="comment"),
    path("<int:pk>/status/", views.TicketStatusHTMXView.as_view(), name="htmx-status"),
    path("<int:pk>/assign/", views.TicketAssignHTMXView.as_view(), name="htmx-assign"),
]
