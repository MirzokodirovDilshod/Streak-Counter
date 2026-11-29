from django.contrib import admin
from .models import Counter, Quote, Profile, FriendRequest, Completion
admin.site.register(Counter)
admin.site.register(Quote)
admin.site.register(Profile)
admin.site.register(FriendRequest)
admin.site.register(Completion)   