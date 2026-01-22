from django.urls import path
from .views import FavoriteRouteListCreateView, FavoriteRouteDestroyView

urlpatterns = [
    path('', FavoriteRouteListCreateView.as_view(), name='favorite-list-create'),
    path('<int:pk>/', FavoriteRouteDestroyView.as_view(), name='favorite-destroy'),
]