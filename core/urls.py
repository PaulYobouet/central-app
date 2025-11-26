from django.urls import path
from . import views, api_views

urlpatterns = [
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("launch/<int:app_id>/", views.launch_app, name="launch_app"),
]

urlpatterns += [
    path("api/login/", api_views.api_login, name="api_login"),
    path("api/profile/", api_views.profile_me, name="api_profile"),
    path("api/profile/refresh_token/", api_views.refresh_profile_token, name="api_refresh_profile_token"),
    path("api/applications/", api_views.authorized_applications, name="api_authorized_applications"),
    path("api/validate_token/", api_views.validate_token, name="api_validate_token"),
    path("api/verify_jwt/", api_views.verify_jwt_view, name="api_verify_jwt"),
    path("api/user_apps/<int:user_id>/", api_views.user_apps, name="api_user_apps"),
]
