from django.urls import path
from .views import register, login, google_login

urlpatterns = [
    path('register', register),
    path('login', login),
    path('google/', google_login),
] 