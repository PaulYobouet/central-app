from datetime import timedelta
import uuid

from django.contrib.auth.models import AbstractUser, Group
from django.db import models
from django.utils import timezone

def generate_token():
    return uuid.uuid4().hex

TOKEN_TTL_MINUTES = 10

class CustomUser(AbstractUser):
    pass

class Application(models.Model):
    name = models.CharField(max_length=200)
    url = models.URLField()
    logout_url = models.URLField(blank=True, null=True)
    icon = models.URLField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    allowed_groups = models.ManyToManyField(Group, blank=True)

    def __str__(self):
        return self.name

class UserApplication(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    application = models.ForeignKey(Application, on_delete=models.CASCADE)

    def __str__(self):
        return self.user.username + " - " + self.application.name

class Profile(models.Model):
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE)
    token = models.CharField(max_length=128, default=generate_token)
    token_created = models.DateTimeField(default=timezone.now)

    def refresh_token(self):
        self.token = generate_token()
        self.token_created = timezone.now()
        self.save()
        return self.token

    def token_is_valid(self, token):
        if token != self.token:
            return False
        if timezone.now() > self.token_created + timedelta(minutes=TOKEN_TTL_MINUTES):
            return False
        return True

    def __str__(self):
        return self.user.username


class ConnectionLog(models.Model):
    ACTION_CHOICES = (
        ("login", "login"),
        ("launch_app", "launch_app"),
        ("logout", "logout"),
    )

    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    application = models.ForeignKey(Application, on_delete=models.SET_NULL, null=True, blank=True)
    action = models.CharField(max_length=50, choices=ACTION_CHOICES)
    ip = models.CharField(max_length=50, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} {self.action} {self.created_at}"
