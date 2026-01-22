from django.urls import path
from .views import SearchHistoryListCreateView, DeleteHistoryItemView, DeleteAllHistoryView

urlpatterns = [
    path('', SearchHistoryListCreateView.as_view(), name='search-history-list-create'),
    path('delete/<int:pk>/', DeleteHistoryItemView.as_view(), name='delete-history-item'),
    path('delete/all/', DeleteAllHistoryView.as_view(), name='delete-all-history'),
]