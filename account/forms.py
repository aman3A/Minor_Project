from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import School_Profile

class CustomUserCreationForm(UserCreationForm):
    name = forms.CharField(max_length=300, required=True)
    address = forms.CharField(max_length=500, required=True)
    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ('username','email','password1', 'password2')
    
    def save(self, commit=True):
        user = super().save(commit=commit)
        if commit:
            School_Profile.objects.create(
                user=user,
                name=self.cleaned_data["name"],
                address=self.cleaned_data["address"],
            )
        return user
