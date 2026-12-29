from django.http import JsonResponse
from django.shortcuts import render
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from routes.serializers import RouteRequestSerializer
from routes.services.catalog import load_fuel_stations
from routes.services.planner import PlannerError, plan_route


def health_check(request):
    stations_loaded = 0
    try:
        stations_loaded = len(load_fuel_stations())
    except Exception:
        stations_loaded = 0
    return JsonResponse(
        {
            "status": "ok",
            "stations_loaded": stations_loaded,
        }
    )


def route_map(request):
    return render(
        request,
        "routes/map.html",
        {
            "start": request.GET.get("start", "Chicago, IL"),
            "finish": request.GET.get("finish", "Dallas, TX"),
        },
    )


class RoutePlanView(APIView):
    authentication_classes = []
    permission_classes = []

    def post(self, request):
        serializer = RouteRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {
                    "status": "error",
                    "message": "Invalid request.",
                    "errors": serializer.errors,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            plan = plan_route(
                serializer.validated_data["start"],
                serializer.validated_data["finish"],
            )
        except PlannerError as exc:
            return Response(
                {"status": "error", "message": str(exc)},
                status=exc.status_code,
            )

        return Response({"status": "success", **plan})
