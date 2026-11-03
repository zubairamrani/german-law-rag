"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path

from laws import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/ask', views.ask),
    path('api/ask/stream', views.ask_stream),
    path('api/me', views.me),
    path('api/login', views.login_view),
    path('api/logout', views.logout_view),
    path('api/documents', views.documents),
]
