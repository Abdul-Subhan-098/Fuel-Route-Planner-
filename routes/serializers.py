from rest_framework import serializers


class RouteRequestSerializer(serializers.Serializer):
    start = serializers.JSONField()
    finish = serializers.JSONField()

    def validate(self, attrs):
        start = attrs.get("start")
        finish = attrs.get("finish")
        if start in (None, "", [], {}):
            raise serializers.ValidationError(
                {"start": "Start location is required."}
            )
        if finish in (None, "", [], {}):
            raise serializers.ValidationError(
                {"finish": "Finish location is required."}
            )
        return attrs
