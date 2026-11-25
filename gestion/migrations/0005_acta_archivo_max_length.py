from django.db import migrations, models
import gestion.models


class Migration(migrations.Migration):
    dependencies = [("gestion", "0004_documentoexpediente")]
    operations = [
        migrations.AlterField(
            model_name="acta",
            name="archivo",
            field=models.FileField(max_length=500, upload_to=gestion.models.ruta_acta),
        ),
    ]
