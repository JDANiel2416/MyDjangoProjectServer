from django.shortcuts import render
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from users.models import User
from rest_framework import status
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
from django.conf import settings

def get_user_image_url(user, request=None):
    if not user.image:
        return None
    
    if user.image.startswith('http://') or user.image.startswith('https://'):
        return user.image
    
    if request:
        return request.build_absolute_uri(user.image)

    base_url = f'http://{settings.GLOBAL_IP}:{settings.GLOBAL_HOST}' if hasattr(settings, 'GLOBAL_IP') else ''
    return f'{base_url}{user.image}'


def serialize_user_data(user, request=None):
    return {
        "id": user.id,
        "name": user.name,
        "lastname": user.lastname,
        "email": user.email,
        "phone": user.phone,
        "image": get_user_image_url(user, request),
        "notification_token": user.notification_token,
    }


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def delete_user(request, id_user):
    if str(request.user.id) != str(id_user):
        return Response({"message": "No tienes permiso para eliminar este usuario"}, status=status.HTTP_403_FORBIDDEN)
    try:
        user = User.objects.get(id=id_user)
        user.delete()
        return Response({"message": "Usuario eliminado exitosamente"}, status=status.HTTP_200_OK)
    except User.DoesNotExist:
        return Response({"message": "El usuario no existe"}, status=status.HTTP_404_NOT_FOUND)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_user_by_id(request, id_user):
    try:
        user = User.objects.get(id=id_user)
    except User.DoesNotExist:
        return Response({"message": "El usuario no existe"}, status=status.HTTP_404_NOT_FOUND)
    
    return Response(serialize_user_data(user, request), status=status.HTTP_200_OK)



@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_all_users(request):
    users = User.objects.all()
    all_users_data = [serialize_user_data(user, request) for user in users]
    return Response(all_users_data, status=status.HTTP_200_OK)


@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def update(request, id_user):
    if str(request.user.id) != str(id_user):
        return Response({"message": "No tienes permiso para actualizar este usuario"}, status=status.HTTP_403_FORBIDDEN)
    try:
        user = User.objects.get(id=id_user)
    except User.DoesNotExist:
        return Response({"message": "El usuario no existe"}, status=status.HTTP_404_NOT_FOUND)
        
    name = request.data.get('name', user.name)
    lastname = request.data.get('lastname', user.lastname)
    phone = request.data.get('phone', user.phone)

    user.name = name
    user.lastname = lastname
    user.phone = phone
    user.save()

    return Response(serialize_user_data(user, request), status=status.HTTP_200_OK)


@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def updateWithImage(request, id_user):
    if str(request.user.id) != str(id_user):
        return Response({"message": "No tienes permiso para actualizar este usuario"}, status=status.HTTP_403_FORBIDDEN)
    try:
        user = User.objects.get(id=id_user)
    except User.DoesNotExist:
        return Response({"message": "El usuario no existe"}, status=status.HTTP_404_NOT_FOUND)
        
    name = request.data.get('name', user.name)
    lastname = request.data.get('lastname', user.lastname)
    phone = request.data.get('phone', user.phone)
    image = request.FILES.get('file', None)
    
    user.name = name
    user.lastname = lastname
    user.phone = phone

    if image is not None:
        file_path = f'uploads/users/{user.id}/{image.name}'
        saved_path = default_storage.save(file_path, ContentFile(image.read()))
        # Al subir una nueva imagen, sobreescribimos la URL de Google con nuestra ruta local.
        user.image = default_storage.url(saved_path)
        
    user.save()

    return Response(serialize_user_data(user, request), status=status.HTTP_200_OK)