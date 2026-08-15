
from django.shortcuts import render, redirect
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from .forms import CustomUserCreationForm

def register(request):
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save() # create the user
            return redirect('minor_app:home')   
    
    else:
        form  = CustomUserCreationForm()
    return render(request, 'school_register.html',context={'form':form}) 

def login_view(request):
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect("minor_app:school")  # redirect to homepage/dashboard
    return redirect('minor_app:home')

def logout_view(request):
    logout(request)
    return redirect('minor_app:home')

