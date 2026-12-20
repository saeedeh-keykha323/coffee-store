from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.shipping.models import StoreContactSettings


class StoreContactView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        settings = StoreContactSettings.objects.order_by("-updated_at", "-pk").first()
        if not settings:
            return Response(
                {"phone": "", "email": "", "address": "", "support_hours": ""}
            )
        return Response(
            {
                "phone": settings.phone,
                "email": settings.email,
                "address": settings.address,
                "support_hours": settings.support_hours,
            }
        )
