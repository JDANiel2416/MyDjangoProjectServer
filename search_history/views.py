from rest_framework import generics, permissions, status
from rest_framework.views import APIView
from .models import SearchHistory
from .serializers import SearchHistorySerializer
from django.utils import timezone
from django.db.models import lookups, FloatField
from rest_framework.response import Response

class Approximate(lookups.Lookup):
    lookup_name = 'approx'

    def as_sql(self, compiler, connection):
        lhs, lhs_params = self.process_lhs(compiler, connection)
        rhs, rhs_params = self.process_rhs(compiler, connection)
        params = lhs_params + rhs_params
        return 'ABS(%s - %s) < 0.0001' % (lhs, rhs), params

FloatField.register_lookup(Approximate)

class SearchHistoryListCreateView(generics.ListCreateAPIView):
    serializer_class = SearchHistorySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return SearchHistory.objects.filter(user=self.request.user).order_by('-created_at')

    def perform_create(self, serializer):
        user = self.request.user
        validated_data = serializer.validated_data
        
        existing_entry = SearchHistory.objects.filter(
            user=user,
            origin_lat__approx=validated_data.get('origin_lat'),
            origin_lng__approx=validated_data.get('origin_lng'),
            destination_lat__approx=validated_data.get('destination_lat'),
            destination_lng__approx=validated_data.get('destination_lng')
        ).first()

        if existing_entry:
            existing_entry.created_at = timezone.now()
            existing_entry.save(update_fields=['created_at'])
            serializer.instance = existing_entry
        else:
            serializer.save(user=self.request.user)

class DeleteHistoryItemView(generics.DestroyAPIView):
    permission_classes = [permissions.IsAuthenticated]
    queryset = SearchHistory.objects.all()

    def get_queryset(self):
        return SearchHistory.objects.filter(user=self.request.user)

class DeleteAllHistoryView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request, *args, **kwargs):
        SearchHistory.objects.filter(user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)