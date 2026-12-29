from django.contrib import admin
from django.urls import include, path

from routes.views import route_map

urlpatterns = [
    path("", route_map, name="home-map"),
    path("admin/", admin.site.urls),
    path("api/", include("routes.urls")),
]
