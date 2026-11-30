from django.contrib import admin
from django.urls import path, include
from registre import views
from registre.admin import custom_admin_site

from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    # Page d'accueil
    path('', views.home, name='home'),
    
    # Authentification
    path('accounts/', include('django.contrib.auth.urls')),
    
    # === LA CORRECTION EST ICI ===
    # On place cette route hors de l'influence de 'admin/'
    path('importer-donnees/', views.importer_donnees_web, name='importer_donnees_web'),
    
    # Administration
    path('admin/', custom_admin_site.urls),
    
    # Pages de travail et tableaux de bord
    path('dashboard/', views.dashboard, name='dashboard'),
    path('ajouter-acte/', views.ajouter_acte, name='ajouter_acte'),
    path('modifier-acte/<int:pk>/', views.modifier_acte, name='modifier_acte'),
    path('extrait/<int:pk>/', views.voir_extrait, name='voir_extrait'),
    
    # Routes d'exportation (Clé USB / CSV)
    path('export/integralite/', views.exporter_donnees_completes_json, name='exporter_donnees_completes'),
    path('exporter-registre/', views.exporter_actes_csv, name='exporter_actes'),
    path('exporter-actes/', views.exporter_actes_csv, name='exporter_actes_csv'),
    path('exporter-deces/', views.exporter_deces_csv, name='exporter_deces_csv'),
    path('exporter-mariage/', views.exporter_mariage_csv, name='exporter_mariage_csv'),

    # Impression des certificats
    path('certificat/<int:certificat_id>/imprimer/', views.imprimer_certificat_residence, name='imprimer_certificat'),
    path('certificat-perte/<int:certificat_id>/imprimer/', views.imprimer_certificat_perte, name='imprimer_certificat_perte'),
    
    # Portail public de vérification
    path('verifier-acte/', views.verification_publique_acte, name='verification_publique'),
    path('cgu/', views.cgu, name='cgu'),
    path('confidentialite/', views.confidentialite, name='confidentialite'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
