from django.contrib import admin
from django.urls import path, include
from registre import views
from registre.admin import custom_admin_site
from django.contrib.auth import views as auth_views
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    # Page d'accueil
    path('', views.home, name='home'),
    
    # Authentification
    path('accounts/', include('django.contrib.auth.urls')),
    
    # Importation JSON (Clé USB / Serveur)
    path('importer-donnees/', views.importer_donnees_web, name='importer_donnees_web'),
    
    # Administration Django
    path('admin/', custom_admin_site.urls),
    
    # Pages de travail et tableaux de bord
    path('dashboard/', views.dashboard, name='dashboard'),
    path('ajouter-acte/', views.ajouter_acte, name='ajouter_acte'),
    path('modifier-acte/<int:pk>/', views.modifier_acte, name='modifier_acte'),
    path('extrait/<int:pk>/', views.voir_extrait, name='voir_extrait'),
    
    # Outils du tableau de bord (Registre annuel, Import Excel, Sauvegarde Base)
    path('registre-annuel/imprimer/', views.imprimer_registre_annuel, name='imprimer_registre_annuel'),
    path('importer-excel/', views.importer_naissances_excel, name='importer_naissances_excel'),
    path('sauvegarder-base/', views.sauvegarder_base_sqlite, name='sauvegarder_base_sqlite'),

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
    path('espace/<slug:slug>/', views.service_liste, name='service_liste'),
    path('espace/<slug:slug>/ajouter/', views.service_formulaire, name='service_ajouter'),
    path('espace/<slug:slug>/<int:pk>/modifier/', views.service_formulaire, name='service_modifier'),
    path('connexion/', auth_views.LoginView.as_view(template_name='registre/login.html', redirect_authenticated_user=True), name='login'),
    path('deconnexion/', auth_views.LogoutView.as_view(), name='logout'),
    path('redirection/', views.redirection_espace, name='redirection_espace'),

    # Espace Régional
    path('regional/dashboard/', views.regional_dashboard, name='regional_dashboard'),
    path('regional/agents/', views.regional_agents, name='regional_agents'),
    path('regional/structures/', views.regional_structures, name='regional_structures'),

    # Espace National
    path('national/dashboard/', views.national_dashboard, name='national_dashboard'),
    path('national/regionaux/', views.national_regionaux, name='national_regionaux'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)