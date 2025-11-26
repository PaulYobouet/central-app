from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .models import Application, Profile
from .serializers import ApplicationSerializer, ProfileSerializer, UserSerializer
from .utils.jwt_utils import make_jwt_for_user, verify_jwt

User = get_user_model()


def _extract_jwt(request):
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header.split(" ", 1)[1].strip()
    return request.data.get("jwt") or request.query_params.get("jwt")


def _user_from_jwt(request):
    token = _extract_jwt(request)
    if not token:
        return None, Response({"detail": "jwt_missing"}, status=status.HTTP_400_BAD_REQUEST)

    valid, claims = verify_jwt(token)
    if not valid:
        return None, Response({"detail": "jwt_invalid", "reason": claims}, status=status.HTTP_401_UNAUTHORIZED)

    user_id = claims.get("sub")
    if not user_id:
        return None, Response({"detail": "jwt_missing_sub_claim"}, status=status.HTTP_400_BAD_REQUEST)

    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return None, Response({"detail": "user_not_found"}, status=status.HTTP_404_NOT_FOUND)

    return user, None


def _applications_for_user(user):
    return Application.objects.filter(userapplication__user=user).distinct()


@api_view(["POST"])
@permission_classes([AllowAny])
def api_login(request):
    username = request.data.get("username")
    password = request.data.get("password")

    if not username or not password:
        return Response({"detail": "username_and_password_required"}, status=status.HTTP_400_BAD_REQUEST)

    user = authenticate(request, username=username, password=password)
    if not user:
        return Response({"detail": "invalid_credentials"}, status=status.HTTP_401_UNAUTHORIZED)

    profile, _ = Profile.objects.get_or_create(user=user)
    if request.data.get("refresh_profile_token"):
        profile.refresh_token()

    jwt_token = make_jwt_for_user(user)
    apps = _applications_for_user(user)

    return Response(
        {
            "jwt": jwt_token,
            "expires_in": settings.JWT_EXP_MINUTES * 60,
            "user": UserSerializer(user).data,
            "profile_token": profile.token,
            "applications": ApplicationSerializer(apps, many=True).data,
        }
    )


@api_view(["GET"])
def profile_me(request):
    user, error_response = _user_from_jwt(request)
    if error_response:
        return error_response

    profile, _ = Profile.objects.get_or_create(user=user)
    apps = _applications_for_user(user)
    return Response(
        {
            "user": UserSerializer(user).data,
            "profile": ProfileSerializer(profile).data,
            "applications": ApplicationSerializer(apps, many=True).data,
        }
    )


@api_view(["POST"])
def refresh_profile_token(request):
    user, error_response = _user_from_jwt(request)
    if error_response:
        return error_response

    profile, _ = Profile.objects.get_or_create(user=user)
    new_token = profile.refresh_token()
    return Response({"profile_token": new_token, "token_created": profile.token_created})


@api_view(["GET"])
def authorized_applications(request):
    user, error_response = _user_from_jwt(request)
    if error_response:
        return error_response

    apps = _applications_for_user(user)
    return Response(ApplicationSerializer(apps, many=True).data)


@api_view(["GET"])
@permission_classes([AllowAny])
def validate_token(request):
    token = request.GET.get("token") or request.query_params.get("token") or request.data.get("token")
    if not token:
        return Response({"valid": False, "reason": "no_token"}, status=status.HTTP_400_BAD_REQUEST)

    try:
        profile = Profile.objects.get(token=token)
    except Profile.DoesNotExist:
        return Response({"valid": False, "reason": "not_found"}, status=status.HTTP_404_NOT_FOUND)

    if not profile.token_is_valid(token):
        return Response({"valid": False, "reason": "expired"}, status=status.HTTP_400_BAD_REQUEST)

    return Response(
        {
            "valid": True,
            "user_id": profile.user.id,
            "username": profile.user.username,
        }
    )


@api_view(["GET"])
@permission_classes([AllowAny])
def verify_jwt_view(request):
    jwt_token = _extract_jwt(request)
    if not jwt_token:
        return Response({"valid": False, "reason": "no_jwt"}, status=status.HTTP_400_BAD_REQUEST)
    ok, data = verify_jwt(jwt_token)
    if not ok:
        return Response({"valid": False, "reason": data}, status=status.HTTP_400_BAD_REQUEST)
    return Response({"valid": True, "claims": data})


@api_view(["GET"])
def user_apps(request, user_id):
    apps = Application.objects.filter(userapplication__user__id=user_id)
    return Response(ApplicationSerializer(apps, many=True).data)
