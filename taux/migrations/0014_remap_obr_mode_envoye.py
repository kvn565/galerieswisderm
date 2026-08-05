from django.db import migrations

# Tables portant le champ obr_mode_envoye, toutes migrées vers le
# CharField à 3 valeurs (HORS_LIGNE / TEST / PRODUCTION).
TABLES = [
    'categories_categorie',
    'clients_typeclient',
    'clients_client',
    'taux_tauxtva',
    'fournisseurs_fournisseur',
    'produits_produit',
    'services_service',
    'stock_entreestock',
    'stock_sortiestock',
    'facturer_facture',
    'facturer_devis',
]


def remap(apps, schema_editor):
    with schema_editor.connection.cursor() as cur:
        for table in TABLES:
            # Anciennes valeurs booléennes (SQLite stocke True/False en 0/1)
            cur.execute(
                f"UPDATE {table} SET obr_mode_envoye='PRODUCTION' "
                f"WHERE CAST(obr_mode_envoye AS TEXT) IN ('1','1.0','1.00')"
            )
            cur.execute(
                f"UPDATE {table} SET obr_mode_envoye='HORS_LIGNE' "
                f"WHERE CAST(obr_mode_envoye AS TEXT) IN ('0','0.0','0.00')"
            )
            cur.execute(
                f"UPDATE {table} SET obr_mode_envoye='HORS_LIGNE' "
                f"WHERE obr_mode_envoye IS NULL OR obr_mode_envoye=''"
            )


def reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('categories', '0004_alter_categorie_obr_mode_envoye'),
        ('clients', '0009_alter_client_obr_mode_envoye_and_more'),
        ('devis', '0006_alter_devis_obr_mode_envoye'),
        ('facturer', '0023_alter_facture_obr_mode_envoye'),
        ('fournisseurs', '0004_alter_fournisseur_obr_mode_envoye'),
        ('produits', '0013_alter_produit_obr_mode_envoye'),
        ('services', '0006_alter_service_obr_mode_envoye'),
        ('stock', '0010_alter_entreestock_obr_mode_envoye_and_more'),
        ('taux', '0013_alter_tauxtva_obr_mode_envoye'),
    ]

    operations = [
        migrations.RunPython(remap, reverse),
    ]
