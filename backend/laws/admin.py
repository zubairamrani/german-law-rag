from django.contrib import admin

from .models import Matter

# Lets you add/remove matter members (who may see which client documents) in /admin.
admin.site.register(Matter, filter_horizontal=["members"])
