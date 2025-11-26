from django.contrib import admin
from .models import CustomUser, Application, UserApplication, Profile, ConnectionLog
from django.contrib.auth.admin import UserAdmin

admin.site.register(CustomUser, UserAdmin)
admin.site.register(Application)
admin.site.register(UserApplication)
admin.site.register(Profile)
admin.site.register(ConnectionLog)
 