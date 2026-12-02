from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from app.meal_project.version import get_app_version


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def version(request):
    return Response({"version": get_app_version()})
