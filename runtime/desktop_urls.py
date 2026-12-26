from pathlib import Path

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect
from django.urls import include, path, re_path
from django.views.decorators.csrf import csrf_exempt
from farms.models import Farm, FarmUser
import desktop_media

User = get_user_model()


class Setup(forms.Form):
    farm = forms.CharField(label="Farm name", max_length=255)
    name = forms.CharField(label="Your name", max_length=50)
    email = forms.EmailField(label="Administrator email")
    phone = forms.RegexField(label="Phone number", regex=r"^\d{10}$", max_length=10,
                             help_text="10 digits")
    password = forms.CharField(widget=forms.PasswordInput, strip=False,
                               validators=[validate_password], help_text="At least 8 characters")
    confirm = forms.CharField(label="Repeat password", widget=forms.PasswordInput, strip=False)

    def clean_confirm(self):
        if self.cleaned_data["confirm"] != self.cleaned_data.get("password"):
            raise forms.ValidationError("Passwords must match.")
        return self.cleaned_data["confirm"]


# The launch credential is checked on every request before reaching Django.
@csrf_exempt
@transaction.atomic
def setup(request):
    if User.objects.exists():
        return redirect("/login")
    form = Setup(request.POST if request.method == "POST" else None)
    if form.is_valid():
        data = form.cleaned_data
        user = User.objects.create_superuser(email=data["email"].lower(), password=data["password"],
                                              first_name=data["name"], contact1=data["phone"])
        farm = Farm.objects.create(name=data["farm"], mobile=data["phone"], email=user.email)
        FarmUser.objects.create(farm=farm, user=user, role="owner")
        return redirect("/login")
    template = Path(__file__).with_name("setup.html").read_text(encoding="utf8")
    return HttpResponse(template.replace("<!--fields-->", str(form.as_div())))


def status(request):
    return JsonResponse({"ready": True, "setup": not User.objects.exists()})


urlpatterns = [
    path("desktop/setup/", setup),
    path("desktop/status/", status),
    re_path(r"^media/(?P<key>(?:uploads|users/profile_pics)/[^/\\]+)$", desktop_media.serve),
    path("", include("urls")),
]
