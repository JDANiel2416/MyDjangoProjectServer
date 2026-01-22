from django.urls import path
from .views import BusRoutesListView, CalculateJourneyView

urlpatterns = [
    path('', BusRoutesListView.as_view(), name='bus-routes-list'),

    path('calculate/', CalculateJourneyView.as_view(), name='calculate-journey'),
]