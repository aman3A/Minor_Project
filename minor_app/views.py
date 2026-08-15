from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect
from django.urls import reverse
from datetime import datetime
from account.models import School_Profile
from .models import Class, Teacher, Subject
from django.contrib import messages

def home(request):
    schools = School_Profile.objects.all()
    return render(request, 'home.html', {'schools': schools})

def school(request, school_id=None):
    if school_id:
        try:
            school = School_Profile.objects.get(id=school_id)
        except School_Profile.DoesNotExist:
            return redirect('minor_app:home')
    else:
        if not request.user.is_authenticated:
            return redirect('minor_app:home')
        try:
            school = School_Profile.objects.get(user=request.user)
        except School_Profile.DoesNotExist:
            messages.error(request, 'No school profile linked to this user.')
            return redirect('minor_app:home')

    now = datetime.now()
    month_list = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    
    # Fetch dynamic data from database
    classes = school.classes.all()
    
    # Check for class_id parameter to filter subjects
    class_id = request.GET.get('class_id')
    selected_class = None
    
    if class_id:
        try:
            selected_class = Class.objects.get(id=class_id, school=school)
            subjects = Subject.objects.filter(grade=selected_class).select_related('grade', 'Teacher')
        except Class.DoesNotExist:
            # If class doesn't exist, show all subjects
            subjects = Subject.objects.filter(grade__school=school).select_related('grade', 'Teacher')
    else:
        # Show all subjects if no class filter
        subjects = Subject.objects.filter(grade__school=school).select_related('grade', 'Teacher')
    
    # Get a featured teacher (first active teacher, or any teacher if none available)
    featured_teacher = school.teachers.first()
    
    # Collect teaching records to highlight active days in the calendar
    from teaching.models import TeachingRecord
    import json
    
    records = TeachingRecord.objects.filter(grade__school=school).values('teacher_id', 'subject_id', 'entry_time', 'total_teaching_time')
    
    attendance_data = {}
    monthly_performance = {}
    daily_performance = {}

    for r in records:
        key = f"{r['teacher_id']}_{r['subject_id']}"
        date_str = r['entry_time'].strftime('%Y-%m-%d')
        year_str = r['entry_time'].strftime('%Y')
        month_str = r['entry_time'].strftime('%m') # 01 to 12

        if key not in attendance_data:
            attendance_data[key] = []
        if date_str not in attendance_data[key]:
            attendance_data[key].append(date_str)

        if key not in monthly_performance:
            monthly_performance[key] = {}
        if year_str not in monthly_performance[key]:
            monthly_performance[key][year_str] = {}
        if month_str not in monthly_performance[key][year_str]:
            monthly_performance[key][year_str][month_str] = 0

        if key not in daily_performance:
            daily_performance[key] = {}
        if date_str not in daily_performance[key]:
            daily_performance[key][date_str] = 0

        if r['total_teaching_time']:
            monthly_performance[key][year_str][month_str] += r['total_teaching_time'].total_seconds()
            daily_performance[key][date_str] += r['total_teaching_time'].total_seconds()

    context = {
        "school": school,
        "classes": classes,
        "subjects": subjects,
        "selected_class": selected_class,
        "teacher": featured_teacher,
        "attendance_data": json.dumps(attendance_data),
        "monthly_performance": json.dumps(monthly_performance),
        "daily_performance": json.dumps(daily_performance),
        "month_range": range(6),  # Reduced from 12 for performance
        "box_range": range(10),
        "hour_range": range(0, 24, 2),  # Reduced from 50 for performance
        "month_list": month_list
    }
    return render(request, 'school.html', context=context)

@login_required(login_url='minor_app:home')
def admin_panel(request, id):
    user = request.user
    try:
        school = School_Profile.objects.get(user=user)
    except School_Profile.DoesNotExist:
        messages.error(request, "No school profile linked to this user.")
        return redirect("minor_app:home")
    
    sections = ['class', 'teachers', 'subjects']
    
    if id == 2:  # subjects section
        class_id = request.GET.get('class_id')
        if class_id:
            try:
                selected_class = Class.objects.get(id=class_id, school=school)
                dataList = {
                    "class": Class.objects.filter(school=school),
                    "teachers": Teacher.objects.filter(school=school),
                    "subjects": Subject.objects.filter(grade__school=school, grade=selected_class).select_related('grade', 'Teacher')
                }
                context = {
                    "section_template": f'admin-panel/{sections[id]}.html', 
                    "section_id": id, 
                    "dataList": dataList[sections[id]],
                    "selected_class": selected_class,
                    "filter_applied": True
                }
                return render(request, "admin_panel.html", context=context)
            except Class.DoesNotExist:
                messages.error(request, "Class not found.")
                return redirect('minor_app:admin_panel', id=0)
        else:
            # Show all subjects if no class filter
            dataList = {
                "class": Class.objects.filter(school=school),
                "teachers": Teacher.objects.filter(school=school),
                "subjects": Subject.objects.filter(grade__school=school).select_related('grade', 'Teacher')
            }
    else:
        dataList = {
            "class": Class.objects.filter(school=school),
            "teachers": Teacher.objects.filter(school=school),
            "subjects": Subject.objects.filter(grade__school=school).select_related('grade', 'Teacher')
        }
    
    if id < 0 or id > 2:
        return render(request, "admin_panel.html", context={"section_template": 'admin-panel/class.html', "section_id": 0, "dataList": dataList[sections[0]] })
    return render(request, "admin_panel.html", context={"section_template": f'admin-panel/{sections[id]}.html', "section_id": id, "dataList": dataList[sections[id]] })

@login_required(login_url='minor_app:home')
def create_class(request):
    user = request.user
    try:
        user_school = School_Profile.objects.get(user=user)
    except School_Profile.DoesNotExist:
        messages.error(request, "No school profile linked to this user.")
        return redirect("minor_app:create_class")

    # Get existing class names for this school
    existing_class_names = Class.objects.filter(school=user_school).values_list("name", flat=True)

    if request.method == "POST":
        name = request.POST.get("name")
        cctv = request.POST.get("cctv")

        if not name:    
            messages.error(request, "Please enter a class name.")
        elif name in existing_class_names:
            messages.error(request, "This class name already exists.")
        else:
            if cctv in Class.objects.filter(school=user_school).values_list("cctv", flat=True):
                messages.error(request,"this cctv id already assigned in another class")
            else:
                Class.objects.create(school=user_school, name=name, cctv=cctv)
                messages.success(request, f"Class '{name}' created successfully!")
                return redirect("minor_app:create_class")

    # Only show the current user's school in dropdown
    schools = [user_school]
    return render(request, "admin-panel/create_class.html", {"schools": schools})


@login_required(login_url='minor_app:home')
def delete_class(request, class_name):
     user = request.user
     try:
         school = School_Profile.objects.get(user=user)
     except School_Profile.DoesNotExist:
         messages.error(request, "No school profile linked to this user.")
         return redirect("minor_app:home")
     
     try:
         Class.objects.get(school=school, name=class_name).delete()
     except Class.DoesNotExist:
         messages.error(request, "Class not found.")
         return redirect('minor_app:admin_panel', id=0)
     
     messages.success(request, f"Class '{class_name}' deleted successfully!")
     return redirect('minor_app:admin_panel', id=0)


@login_required(login_url='minor_app:home')
def delete_teacher(request, teacher_id):
     user = request.user
     try:
         school = School_Profile.objects.get(user=user)
     except School_Profile.DoesNotExist:
         messages.error(request, "No school profile linked to this user.")
         return redirect("minor_app:home")
     
     try:
         teacher = Teacher.objects.get(id=teacher_id, school=school)
         teacher_name = teacher.name
         teacher.delete()
     except Teacher.DoesNotExist:
         messages.error(request, "Teacher not found.")
         return redirect('minor_app:admin_panel', id=1)
     
     messages.success(request, f"Teacher '{teacher_name}' deleted successfully!")
     return redirect('minor_app:admin_panel', id=1)


@login_required(login_url='minor_app:home')
def create_teacher(request):
    user = request.user
    try:
        user_school = School_Profile.objects.get(user=user)
    except School_Profile.DoesNotExist:
        messages.error(request, "No school profile linked to this user.")
        return redirect("minor_app:create_teacher")
    
    if request.method == 'POST':
        name = request.POST.get('name')
        img = request.FILES.get('img')  # Use FILES for file uploads
        phone = request.POST.get('phone')
        email = request.POST.get('email')
        address = request.POST.get('address')
        whatsapp = request.POST.get('whatsapp')
        facebook = request.POST.get('facebook')
        linkedin = request.POST.get('linkedin')

        # Validation
        if not name:
            messages.error(request, "Please enter teacher name.")
        elif not email:
            messages.error(request, "Please enter teacher email.")
        elif not img:
            messages.error(request, "Please upload a teacher image.")
        elif Teacher.objects.filter(email=email, school=user_school).exists():
            messages.error(request, "A teacher with this email already exists in your school.")
        else:
            try:
                Teacher.objects.create(
                    name=name,
                    img=img,
                    phone=phone,
                    email=email,
                    address=address,
                    whatsapp=whatsapp,
                    facebook=facebook,
                    linkedin=linkedin,
                    school=user_school
                )
                messages.success(request, "Teacher added successfully!")
                return redirect('minor_app:create_teacher')
            except Exception as e:
                messages.error(request, f"Error creating teacher: {str(e)}")

    return render(request, 'admin-panel/create_teacher.html')


@login_required(login_url='minor_app:home')
def edit_class(request, class_id):
    user = request.user
    try:
        school = School_Profile.objects.get(user=user)
    except School_Profile.DoesNotExist:
        messages.error(request, "No school profile linked to this user.")
        return redirect("minor_app:home")
    
    try:
        class_obj = Class.objects.get(id=class_id, school=school)
    except Class.DoesNotExist:
        messages.error(request, "Class not found.")
        return redirect('minor_app:admin_panel', id=0)
    
    if request.method == 'POST':
        name = request.POST.get('name')
        cctv = request.POST.get('cctv')
        
        if not name:
            messages.error(request, "Please enter a class name.")
        elif name != class_obj.name and Class.objects.filter(school=school, name=name).exists():
            messages.error(request, "This class name already exists.")
        elif cctv != class_obj.cctv and Class.objects.filter(school=school, cctv=cctv).exists():
            messages.error(request, "This CCTV ID is already assigned to another class.")
        else:
            class_obj.name = name
            class_obj.cctv = cctv
            class_obj.save()
            messages.success(request, f"Class '{name}' updated successfully!")
            return redirect('minor_app:admin_panel', id=0)
    
    return render(request, 'admin-panel/edit_class.html', {'class_obj': class_obj})


@login_required(login_url='minor_app:home')
def edit_teacher(request, teacher_id):
    user = request.user
    try:
        school = School_Profile.objects.get(user=user)
    except School_Profile.DoesNotExist:
        messages.error(request, "No school profile linked to this user.")
        return redirect("minor_app:home")
    
    try:
        teacher = Teacher.objects.get(id=teacher_id, school=school)
    except Teacher.DoesNotExist:
        messages.error(request, "Teacher not found.")
        return redirect('minor_app:admin_panel', id=1)
    
    if request.method == 'POST':
        name = request.POST.get('name')
        img = request.FILES.get('img') if request.FILES.get('img') else teacher.img
        phone = request.POST.get('phone')
        email = request.POST.get('email')
        address = request.POST.get('address')
        whatsapp = request.POST.get('whatsapp')
        facebook = request.POST.get('facebook')
        linkedin = request.POST.get('linkedin')
        
        if not name:
            messages.error(request, "Please enter teacher name.")
        elif not email:
            messages.error(request, "Please enter teacher email.")
        elif email != teacher.email and Teacher.objects.filter(email=email, school=school).exists():
            messages.error(request, "A teacher with this email already exists in your school.")
        else:
            teacher.name = name
            teacher.img = img
            teacher.phone = phone
            teacher.email = email
            teacher.address = address
            teacher.whatsapp = whatsapp
            teacher.facebook = facebook
            teacher.linkedin = linkedin
            teacher.save()
            messages.success(request, f"Teacher '{name}' updated successfully!")
            return redirect('minor_app:admin_panel', id=1)
    
    return render(request, 'admin-panel/edit_teacher.html', {'teacher': teacher})


@login_required(login_url='minor_app:home')
def create_subject(request):
    user = request.user
    try:
        user_school = School_Profile.objects.get(user=user)
    except School_Profile.DoesNotExist:
        messages.error(request, "No school profile linked to this user.")
        return redirect("minor_app:create_subject")

    # Check if coming from a specific class
    class_id = request.GET.get('class_id')
    selected_class = None
    if class_id:
        try:
            selected_class = Class.objects.get(id=class_id, school=user_school)
        except Class.DoesNotExist:
            pass  # Ignore invalid class_id

    if request.method == 'POST':
        name = request.POST.get('name')
        credit_hour = request.POST.get('credit_hour')
        grade_id = request.POST.get('grade')
        teacher_id = request.POST.get('teacher')

        # Validation
        if not name:
            messages.error(request, "Please enter subject name.")
        elif Subject.objects.filter(grade__id=grade_id, grade__school=user_school, name=name).exists():
            messages.error(request, f"A subject with the name '{name}' already exists in {grade.name}.")
        else:
            try:
                grade = Class.objects.get(id=grade_id, school=user_school)
                teacher = None
                if teacher_id:
                    teacher = Teacher.objects.get(id=teacher_id, school=user_school)

                Subject.objects.create(
                    name=name,
                    credit_hour=credit_hour or 1,
                    grade=grade,
                    Teacher=teacher
                )
                messages.success(request, f"Subject '{name}' added to {grade.name} successfully!")
                
                # Redirect back to filtered view if came from a class
                if selected_class:
                    return redirect(reverse('minor_app:admin_panel', args=[2]) + f'?class_id={selected_class.id}')
                return redirect('minor_app:create_subject')
            except Exception as e:
                messages.error(request, f"Error creating subject: {str(e)}")

    # Get data for form
    classes = Class.objects.filter(school=user_school)
    teachers = Teacher.objects.filter(school=user_school)
    
    context = {
        'classes': classes,
        'teachers': teachers,
        'selected_class': selected_class,
    }
    return render(request, 'admin-panel/create_subject.html', context)


@login_required(login_url='minor_app:home')
def delete_subject(request, subject_id):
    user = request.user
    try:
        school = School_Profile.objects.get(user=user)
    except School_Profile.DoesNotExist:
        messages.error(request, "No school profile linked to this user.")
        return redirect("minor_app:home")

    # Store the class_id from the query parameters to redirect back to filtered view
    class_id = request.GET.get('class_id')

    try:
        subject = Subject.objects.get(id=subject_id, grade__school=school)
        subject_name = subject.name
        subject_class_id = subject.grade.id
        subject.delete()
    except Subject.DoesNotExist:
        messages.error(request, "Subject not found.")
        return redirect('minor_app:admin_panel', id=2)

    messages.success(request, f"Subject '{subject_name}' deleted successfully!")
    
    # Redirect back to filtered view if class_id was provided, otherwise redirect to general subjects view
    if class_id:
        return redirect(reverse('minor_app:admin_panel', args=[2]) + f'?class_id={class_id}')
    return redirect('minor_app:admin_panel', id=2)


@login_required(login_url='minor_app:home')
def edit_subject(request, subject_id):
    user = request.user
    try:
        school = School_Profile.objects.get(user=user)
    except School_Profile.DoesNotExist:
        messages.error(request, "No school profile linked to this user.")
        return redirect("minor_app:home")

    # Store the class_id from the query parameters to redirect back to filtered view
    class_id = request.GET.get('class_id')

    try:
        subject = Subject.objects.get(id=subject_id, grade__school=school)
    except Subject.DoesNotExist:
        messages.error(request, "Subject not found.")
        return redirect('minor_app:admin_panel', id=2)

    if request.method == 'POST':
        name = request.POST.get('name')
        credit_hour = request.POST.get('credit_hour')
        grade_id = request.POST.get('grade')
        teacher_id = request.POST.get('teacher')

        if not name:
            messages.error(request, "Please enter subject name.")
        elif name != subject.name and Subject.objects.filter(grade__school=school, name=name).exists():
            messages.error(request, "A subject with this name already exists in your school.")
        else:
            try:
                grade = Class.objects.get(id=grade_id, school=school)
                teacher = None
                if teacher_id:
                    teacher = Teacher.objects.get(id=teacher_id, school=school)

                subject.name = name
                subject.credit_hour = credit_hour or 1
                subject.grade = grade
                subject.Teacher = teacher
                subject.save()
                messages.success(request, f"Subject '{name}' updated successfully!")
                
                # Redirect back to filtered view if class_id was provided, otherwise redirect to general subjects view
                if class_id:
                    return redirect(reverse('minor_app:admin_panel', args=[2]) + f'?class_id={class_id}')
                return redirect('minor_app:admin_panel', id=2)
            except Exception as e:
                messages.error(request, f"Error updating subject: {str(e)}")

    # Get data for form
    classes = Class.objects.filter(school=school)
    teachers = Teacher.objects.filter(school=school)
    return render(request, 'admin-panel/edit_subject.html', {
        'subject': subject,
        'classes': classes,
        'teachers': teachers
    })