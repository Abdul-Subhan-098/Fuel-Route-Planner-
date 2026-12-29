from django.urls import path

from routes import views

urlpatterns = [
    path("health/", views.health_check, name="health-check"),
    path("route/", views.RoutePlanView.as_view(), name="route-plan"),
    path("route/map/", views.route_map, name="route-map"),
]
