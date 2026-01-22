from django.conf import settings
from django.shortcuts import get_object_or_404, render
import bcrypt
from rest_framework.response import Response
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework import status
from users.serializers import UserSerializer
from users.models import User  # Import User model
from rest_framework_simplejwt.tokens import RefreshToken
import string
import random
from google.oauth2 import id_token
from google.auth.transport import requests

# Create your views here.
#GET ->OBTENER 
#POST ->CREAR
#PUT ->ACTUALIZAR
#DELETE ->BORRAR
# 201 CREACION EXITOSA
#400 ERROR DE SOLICITUD

@api_view(['POST'])
@permission_classes([AllowAny])
def register(request):
    serializer = UserSerializer(data=request.data)
    if serializer.is_valid():
        user = serializer.save()

        refresh_token = getCustomTokenForUser(user)
        access_token = str(refresh_token.access_token)

        response_data = {
            "user": {
                "id": user.id,
                "name": user.name,
                "lastname": user.lastname,
                "email": user.email,
                "phone": user.phone,
                #"image": f'http://{settings.GLOBAL_IP}:{settings.GLOBAL_HOST}{user.image}' if user.image else None,
                "image": f'{settings.GLOBAL_IP}{user.image}' if user.image else None,
                "notification_token": user.notification_token,
            },
            'token': 'Bearer '+ access_token,
        }
        return Response(response_data, status=status.HTTP_201_CREATED)
    
    error_messages = []
    for field, errors in serializer.errors.items():
        for error in errors:
            error_messages.append(f"{field}: {error}")

    error_response = {
        "message": error_messages,
        "statusCode": status.HTTP_400_BAD_REQUEST,
    }
    return Response(error_response, status=status.HTTP_400_BAD_REQUEST)

def getCustomTokenForUser(user):
    refresh_token = RefreshToken.for_user(user)
    del refresh_token.payload['user_id']
    refresh_token.payload['id'] = user.id
    refresh_token.payload['name'] = user.name
    return refresh_token

@api_view(['POST'])
@permission_classes([AllowAny])
def login (request):
    email = request.data.get('email')
    password = request.data.get('password')

    if not email or not password:
        return Response(
            {
                "message": "El email y el password son obligatorios",
                "statusCode": status.HTTP_400_BAD_REQUEST,
            }, 
            status=status.HTTP_400_BAD_REQUEST
        )   
    try:
        user = User.objects.get(email=email)
    except User.DoesNotExist:
        return Response(
            {
                "message": "El email o el password no son validos",
                "statusCode": status.HTTP_401_UNAUTHORIZED
            }, 
            status=status.HTTP_401_UNAUTHORIZED
        )
    
    if bcrypt.checkpw(password.encode('utf-8'), user.password.encode('utf-8')):
        refresh_token = getCustomTokenForUser(user)
        access_token = str(refresh_token.access_token)
        
        user_data = {
            "user":{
                "id": user.id,
                "name": user.name,
                "lastname": user.lastname,
                "email": user.email,
                "phone": user.phone,
                #"image": f'http://{settings.GLOBAL_IP}:{settings.GLOBAL_HOST}{user.image}' if user.image else None,
                "image": f'{settings.GLOBAL_IP}{user.image}' if user.image else None,
                "notification_token": user.notification_token,
            },
            'token': 'Bearer '+ access_token,
        }
        return Response(user_data, status=status.HTTP_200_OK)
    else:
        return Response(
            {
                "message": "La contraseña no es valida",
                "statusCode": status.HTTP_401_UNAUTHORIZED
            }, 
            status=status.HTTP_401_UNAUTHORIZED
        )
    
@api_view(['POST'])
@permission_classes([AllowAny])
def google_login(request):
    try:
        token = request.data.get('id_token')
        if not token:
            return Response({"message": "No se proporcionó el id_token"}, status=status.HTTP_400_BAD_REQUEST)

        idinfo = id_token.verify_oauth2_token(token, requests.Request(), settings.GOOGLE_CLIENT_ID)

        email = idinfo.get('email')
        if not email:
            return Response({"message": "El token de Google no contiene un email."}, status=status.HTTP_400_BAD_REQUEST)

        full_name = idinfo.get('name', '').split()
        name_from_google = full_name[0] if full_name else email.split('@')[0]
        lastname_from_google = ' '.join(full_name[1:]) if len(full_name) > 1 else ''
        image_from_google = idinfo.get('picture')

        try:
            user = User.objects.get(email=email)
            print(f"Usuario {email} encontrado. Actualizando datos y iniciando sesión.")
            
            # --- LÓGICA DE ACTUALIZACIÓN ---
            # Siempre actualizamos el nombre y apellido con lo más reciente de Google.
            user.name = name_from_google
            user.lastname = lastname_from_google
            
            # Solo actualizamos la imagen si el usuario NO ha subido una propia.
            # Una imagen propia empieza con '/media/', la de Google con 'https://'.
            if not user.image or not user.image.startswith('/media/'):
                user.image = image_from_google
            
            user.save()

        except User.DoesNotExist:
            print(f"Usuario {email} no encontrado. Creando nueva cuenta.")
            chars = string.ascii_letters + string.digits + string.punctuation
            random_password = ''.join(random.choice(chars) for i in range(16))
            hashed_password = bcrypt.hashpw(random_password.encode('utf-8'), bcrypt.gensalt())

            user = User.objects.create(
                name=name_from_google,
                lastname=lastname_from_google,
                email=email,
                image=image_from_google,
                password=hashed_password.decode('utf-8'),
                phone=''
            )

        refresh_token = getCustomTokenForUser(user)
        access_token = str(refresh_token.access_token)
        
        # Usamos la función de serialización de la app de users para consistencia
        # Nota: asegúrate de que serialize_user_data esté disponible para ser importada
        # Si está en users/views.py, puedes importarla.
        try:
            from users.views import serialize_user_data
            response_data = {
                "user": serialize_user_data(user, request),
                'token': 'Bearer '+ access_token,
            }
        except ImportError: # Fallback por si no se puede importar
            response_data = {
                "user": {
                    "id": user.id, "name": user.name, "lastname": user.lastname,
                    "email": user.email, "phone": user.phone, "image": user.image,
                    "notification_token": user.notification_token,
                },
                'token': 'Bearer '+ access_token,
            }
        
        return Response(response_data, status=status.HTTP_200_OK)

    except ValueError as e:
        return Response({"message": f"Token inválido: {e}"}, status=status.HTTP_401_UNAUTHORIZED)
    except Exception as e:
        import traceback
        traceback.print_exc()
        return Response({"message": f"Ocurrió un error en el servidor: {e}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    