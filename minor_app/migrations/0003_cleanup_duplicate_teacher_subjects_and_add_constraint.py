# Generated migration with data cleanup

from django.db import migrations, models


def remove_duplicate_teachers(apps, schema_editor):
    """
    Remove duplicate teacher assignments in the same class.
    Keep only the first subject for each teacher in each class.
    """
    Subject = apps.get_model('minor_app', 'Subject')
    
    # Group subjects by (teacher, class) and find duplicates
    seen = set()
    duplicates = []
    
    for subject in Subject.objects.filter(Teacher__isnull=False).order_by('grade', 'Teacher', 'id'):
        key = (subject.Teacher_id, subject.grade_id)
        if key in seen:
            # This is a duplicate - mark for deletion
            duplicates.append(subject.id)
        else:
            seen.add(key)
    
    # Delete duplicates
    if duplicates:
        Subject.objects.filter(id__in=duplicates).update(Teacher=None)


def reverse_cleanup(apps, schema_editor):
    """Reverse operation does nothing as we only unassigned teachers"""
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('minor_app', '0002_alter_subject_unique_together'),
    ]

    operations = [
        migrations.RunPython(remove_duplicate_teachers, reverse_cleanup),
        migrations.AddConstraint(
            model_name='subject',
            constraint=models.UniqueConstraint(
                condition=models.Q(('Teacher__isnull', False)),
                fields=('Teacher', 'grade'),
                name='unique_teacher_per_class'
            ),
        ),
    ]
