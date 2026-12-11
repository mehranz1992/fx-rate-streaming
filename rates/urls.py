from django.urls import path

from rates.views import AllRateView, SinglePairRateView

urlpatterns = [
    path("rates/", AllRateView.as_view(), name="all-rates"),
    path("rates/<str:ccy_couple>/", SinglePairRateView.as_view(), name="single-pair-rate"),
]