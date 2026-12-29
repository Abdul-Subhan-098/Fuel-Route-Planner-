
from rest_framework import serializers


class RouteRequestSerializer(serializers.Serializer):
    start_location = serializers.CharField(
        max_length=255,
        trim_whitespace=True
    )

    end_location = serializers.CharField(
        max_length=255,
        trim_whitespace=True
    )

    def validate(self, attrs):
        if (
            attrs["start_location"].casefold()
            == attrs["end_location"].casefold()
        ):
            raise serializers.ValidationError(
                "Start and destination locations must be different."
            )

        return attrs
