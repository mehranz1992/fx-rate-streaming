# Create your views here.
from django.conf import settings
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from rates.cache_service import get_rates


class AllRateView(APIView):
    def get(self, request):
        results = get_rates(settings.CURRENCY_PAIRS)
        return Response(results)


class SinglePairRateView(APIView):
    def get(self, request, ccy_couple):
        ccy_couple = ccy_couple.upper()

        if ccy_couple not in settings.CURRENCY_PAIRS:
            return Response({"detail": "Unknown currency pair"}, status=status.HTTP_404_NOT_FOUND)

        results = get_rates([ccy_couple])

        if not results:
            return Response({"detail": "No active rate"}, status=status.HTTP_404_NOT_FOUND, )

        return Response(results[0])
