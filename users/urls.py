from django.urls import path
from .views import update , updateWithImage, get_user_by_id, get_all_users, delete_user

urlpatterns = [
    path('<id_user>', update),
    path('delete/<id_user>', delete_user, name='user_delete'),
    path('', get_all_users),
    path('findById/<id_user>', get_user_by_id),
    path('upload/<id_user>', updateWithImage),
]