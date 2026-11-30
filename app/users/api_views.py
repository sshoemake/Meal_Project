from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from app.users.authentication import ProfileTokenAuthentication


@api_view(["GET"])
@authentication_classes([ProfileTokenAuthentication])
@permission_classes([IsAuthenticated])
def me(request):
    return Response({"authenticated": True, "username": request.user.get_username()})
