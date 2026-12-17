from django.db import migrations


ROLES = [
    ("Buyer", "Покупатель объектов ИС"),
    ("Author", "Автор (продавец) объектов ИС"),
    ("Moderator", "Модератор объектов ИС"),
    ("Admin", "Администратор платформы"),
    ("Arbitrator", "Арбитр споров по сделкам"),
]


def create_roles(apps, schema_editor):
    Role = apps.get_model("core", "Role")
    for name, description in ROLES:
        Role.objects.get_or_create(name=name, defaults={"description": description})


def delete_roles(apps, schema_editor):
    Role = apps.get_model("core", "Role")
    Role.objects.filter(name__in=[name for name, _ in ROLES]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0002_role_userrole"),
    ]

    operations = [
        migrations.RunPython(create_roles, delete_roles),
    ]
