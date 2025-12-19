from django.urls import path
from . import views

app_name = 'dashboard_app'

urlpatterns = [
    path('', views.dashboard_view, name='dashboard_view'),
    path('boletim/', views.consulta_boletim, name='consulta_boletim'),
    path('importar/', views.importar_mapa_notas, name='importar_mapa'),
    path('curso/<int:curso_id>/turmas/', views.turmas_por_curso, name='turmas_por_curso'),
    path('turma/<str:turma_id>/estatisticas/', views.estatisticas_turma, name='estatisticas_turma'),
    
    # ROTA DEFINIDA: O 'name' aqui tem o "s" no final
    path('aluno/<str:matricula>/estatisticas/', views.estatisticas_aluno, name='estatisticas_aluno'),
]