import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('dca', '0004_alter_dcastrategy_owner_and_more'),
    ]

    operations = [
        migrations.CreateModel(
            name='DCASell',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('date', models.DateField(verbose_name='Date')),
                ('amount_sold', models.DecimalField(decimal_places=30, max_digits=42, verbose_name='Amount Sold')),
                ('unit_price', models.DecimalField(decimal_places=30, max_digits=42, verbose_name='Unit Price')),
                ('notes', models.TextField(blank=True, null=True, verbose_name='Notes')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('strategy', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='sells', to='dca.dcastrategy', verbose_name='Strategy')),
            ],
            options={
                'verbose_name': 'DCA Sell',
                'verbose_name_plural': 'DCA Sells',
                'ordering': ['-date'],
            },
        ),
    ]
