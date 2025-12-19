from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.db import transaction
from django.contrib.auth.decorators import login_required
# IMPORTAÇÃO ADICIONADA: Proteção específica para membros da equipe (Admin)
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Avg, Count
from decimal import Decimal, InvalidOperation
import openpyxl
import xlrd
import json
import re
import unicodedata
import io
import base64
import matplotlib
matplotlib.use('Agg') 
import matplotlib.pyplot as plt

from .models import (
    Aluno, Boletim, Turma, Curso,
    Serie, Turno, Disciplina, AlunoTurma
)

# ======================================================
# DASHBOARD PRINCIPAL (PROTEGIDO)
# ======================================================

@staff_member_required
def dashboard_view(request):
    """Apenas usuários Staff acessam a listagem de cursos."""
    cursos = Curso.objects.all()
    return render(request, 'dashboard_app/dashboard.html', {'cursos': cursos})

@staff_member_required
def turmas_por_curso(request, curso_id):
    """Apenas usuários Staff acessam a listagem de turmas."""
    curso = get_object_or_404(Curso, id=curso_id)
    turmas = Turma.objects.filter(curso=curso)
    return render(request, 'dashboard_app/turmas_list.html', {
        'curso': curso, 
        'turmas': turmas
    })

# ======================================================
# ESTATÍSTICAS E GRÁFICOS (PROTEGIDO)
# ======================================================

import io
import base64
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from django.db.models import Avg, Count
from django.shortcuts import render, get_object_or_404
from django.contrib.admin.views.decorators import staff_member_required
from .models import Turma, Boletim, AlunoTurma

@staff_member_required
def estatisticas_turma(request, turma_id):
    turma = get_object_or_404(Turma, id=turma_id)
    boletins_turma = Boletim.objects.filter(turma_id=turma_id, turma_ano=turma.ano)
    
    media_geral = boletins_turma.aggregate(Avg('final'))['final__avg'] or 0
    total_alunos = AlunoTurma.objects.filter(turma_id=turma_id, turma_ano=turma.ano).count()
    
    # --- CONFIGURAÇÃO DE PALETA E ESTILO ---
    ROSA_NEON = '#ff2d55'
    ROSA_SOFT = '#ff8da1'
    BRANCO = '#ffffff'
    CINZA_DETALHE = '#444444'
    
    plt.rcParams.update({
        'text.color': BRANCO,
        'axes.labelcolor': BRANCO,
        'xtick.color': BRANCO,
        'ytick.color': BRANCO,
        'figure.facecolor': 'none',
        'axes.facecolor': 'none',
        'font.family': 'sans-serif',
        'font.sans-serif': ['Verdana']
    })

    def salvar_grafico():
        buf = io.BytesIO()
        plt.savefig(buf, format='png', bbox_inches='tight', transparent=True, dpi=130)
        plt.close()
        return base64.b64encode(buf.getvalue()).decode('utf-8')

    # --- 1. EVOLUÇÃO BIMESTRAL ---
    stats_bim = boletins_turma.aggregate(b1=Avg('bimestre1'), b2=Avg('bimestre2'), b3=Avg('bimestre3'), b4=Avg('bimestre4'))
    labels = ['1º Bim', '2º Bim', '3º Bim', '4º Bim']
    valores = [float(stats_bim[k] or 0) for k in ['b1', 'b2', 'b3', 'b4']]
    
    plt.figure(figsize=(8, 4))
    plt.plot(labels, valores, color=ROSA_NEON, linewidth=4, marker='o', markersize=12, markeredgecolor=BRANCO)
    plt.fill_between(labels, valores, color=ROSA_NEON, alpha=0.1)
    for i, v in enumerate(valores):
        plt.text(i, v + 0.4, f'{v:.2f}', ha='center', fontweight='bold', color=BRANCO, fontsize=11)
    plt.title('Média Evolutiva da Turma', fontsize=14, fontweight='bold', pad=25)
    plt.ylim(0, 11)
    plt.gca().spines[['top', 'right', 'left', 'bottom']].set_visible(False)
    plt.grid(axis='y', linestyle='--', alpha=0.2, color=BRANCO)
    evolucao_img = salvar_grafico()

    # --- 2. LOLLIPOP DE DISCIPLINAS ---
    disc_stats = boletins_turma.values('disciplina__descricao').annotate(media=Avg('final')).order_by('media')
    d_labels = [d['disciplina__descricao'][:14] for d in disc_stats]
    d_valores = [float(d['media'] or 0) for d in disc_stats]

    plt.figure(figsize=(8, 6))
    plt.hlines(y=d_labels, xmin=0, xmax=d_valores, color=CINZA_DETALHE, alpha=0.5, linewidth=2)
    plt.hlines(y=d_labels, xmin=0, xmax=d_valores, color=ROSA_NEON, linewidth=4, alpha=0.8)
    plt.plot(d_valores, d_labels, "o", color=ROSA_NEON, markersize=14, markeredgecolor=BRANCO)
    for i, v in enumerate(d_valores):
        plt.text(v + 0.3, i, f'{v:.1f}', va='center', fontweight='bold', color=BRANCO)
    plt.title('Performance por Disciplina', fontsize=14, fontweight='bold', pad=20)
    plt.xlim(0, 11)
    plt.gca().spines[['top', 'right', 'bottom', 'left']].set_visible(False)
    plt.grid(axis='x', linestyle='--', alpha=0.2, color=BRANCO)
    heatmap_img = salvar_grafico()

    # --- 3. DONUT DE STATUS ---
    status_data = boletins_turma.values('status').annotate(total=Count('aluno_matricula', distinct=True))
    s_labels = [f"{(s['status'] or 'N/A')}\n({s['total']} Alunos)" for s in status_data]
    s_valores = [s['total'] for s in status_data]

    plt.figure(figsize=(6, 6))
    cores = [ROSA_NEON, '#2a2a2a', ROSA_SOFT, '#555555']
    plt.pie(s_valores, labels=s_labels, autopct='%1.1f%%', startangle=140, 
            colors=cores, wedgeprops={'width': 0.4, 'edgecolor': BRANCO, 'linewidth': 2},
            pctdistance=0.75, textprops={'fontsize': 10, 'weight': 'bold', 'color': BRANCO})
    plt.title('Panorama de Aprovação', fontsize=14, fontweight='bold')
    status_img = salvar_grafico()

    # --- 4. BARRAS DE FALTAS ---
    falta_stats = boletins_turma.values('disciplina__descricao').annotate(falta=Avg('faltaspercent')).order_by('-falta')[:5]
    f_labels = [f['disciplina__descricao'][:10] for f in falta_stats]
    f_valores = [float(f['falta'] or 0) for f in falta_stats]

    plt.figure(figsize=(8, 4))
    bars = plt.bar(f_labels, f_valores, color=ROSA_SOFT, alpha=0.7, edgecolor=ROSA_NEON, linewidth=2)
    plt.axhline(y=25, color=BRANCO, linestyle='--', alpha=0.5, label='Limite 25%')
    for bar in bars:
        height = bar.get_height()
        plt.text(bar.get_x() + bar.get_width()/2., height + 0.5, f'{height:.1f}%', 
                 ha='center', weight='bold', color=BRANCO)
    plt.title('Taxa de Absenteísmo (Faltas %)', fontsize=14, fontweight='bold', pad=20)
    plt.ylim(0, max(f_valores + [30]))
    plt.gca().spines[['top', 'right', 'left']].set_visible(False)
    plt.grid(axis='y', linestyle='--', alpha=0.2, color=BRANCO)
    frequencia_img = salvar_grafico()

    contexto = {
        'title': f'Análise de Dados | Turma {turma_id}',
        'turma': turma,
        'media_geral': round(float(media_geral), 2),
        'total_alunos': total_alunos,
        'evolucao': evolucao_img,
        'heatmap': heatmap_img,
        'grafico_status': status_img,
        'grafico_frequencia': frequencia_img,
    }
    return render(request, 'dashboard_app/dashboard_estatisticas.html', contexto)

# ======================================================
# CONSULTA DE BOLETIM (PÚBLICO/ALUNO)
# ======================================================

def consulta_boletim(request):
    """Esta view continua acessível para alunos consultarem suas notas."""
    contexto = {'aluno': None, 'boletins_por_ano': {}, 'erro': None}
    if request.method == 'POST':
        matricula = request.POST.get('matricula')
        try:
            aluno = Aluno.objects.get(matricula=matricula)
            contexto['aluno'] = aluno
            boletins = Boletim.objects.filter(aluno_matricula=aluno).select_related('disciplina').order_by('-turma_ano', 'disciplina__descricao')
            for b in boletins:
                contexto['boletins_por_ano'].setdefault(b.turma_ano, []).append(b)
        except Aluno.DoesNotExist:
            contexto['erro'] = "Matrícula não encontrada."
    return render(request, 'dashboard_app/boletim_aluno.html', contexto)

# ======================================================
# IMPORTAÇÃO DE MAPA DE NOTAS (ALTAMENTE PROTEGIDO)
# ======================================================

@staff_member_required
def importar_mapa_notas(request):
    """MUDANÇA: @staff_member_required garante que só admins importem dados."""
    contexto = {}
    if 'dados_importacao' in request.session:
        dados = json.loads(request.session['dados_importacao'])
        contexto.update(dados.get('header', {}))
        contexto['alunos_dados'] = dados.get('alunos', [])

    if request.method == 'POST':
        try:
            if 'confirmar_importacao' in request.POST:
                _processar_importacao(request)
                messages.success(request, "Importação concluída com sucesso!")
                del request.session['dados_importacao']
                return redirect('dashboard_app:dashboard_view')
            elif 'planilha' in request.FILES:
                _processar_preview_planilha(request, contexto)
        except Exception as e:
            messages.error(request, f"Erro: {e}")

    return render(request, 'dashboard_app/importar_mapa.html', contexto)

# ======================================================
# FUNÇÕES AUXILIARES E PROCESSAMENTO (INTERNO)
# ======================================================

def _processar_importacao(request):
    dados = json.loads(request.session['dados_importacao'])
    header = dados['header']
    alunos = dados['alunos']

    with transaction.atomic():
        curso = Curso.objects.get(descricao__icontains=header['curso'])
        serie = Serie.objects.get(descricao__startswith=header['serie'])
        turno = Turno.objects.get(descricao__iexact=header['turno'])

        turma, _ = Turma.objects.get_or_create(
            id=header['turma_id'],
            ano=header['ano'],
            defaults={
                'descricao': header['turma_id'],
                'curso': curso,
                'serie': serie,
                'turno': turno
            }
        )

        disciplinas_db = {_normalize_str(d.descricao): d for d in Disciplina.objects.all()}

        for aluno_data in alunos:
            aluno, _ = Aluno.objects.get_or_create(
                matricula=aluno_data['matricula'],
                defaults={'nome': aluno_data['nome']}
            )
            AlunoTurma.objects.get_or_create(
                aluno_matricula=aluno, turma_id=turma.id, turma_ano=turma.ano
            )

            for b in aluno_data['boletins']:
                disciplina = disciplinas_db.get(_normalize_str(b['disciplina']))
                if not disciplina: continue

                defaults = {}
                campos_decimal = ['bimestre1', 'bimestre2', 'recusem1', 'bimestre3', 'bimestre4', 'recusem2', 'recfinal', 'final']
                for campo in campos_decimal:
                    valor = b.get(campo)
                    if valor not in (None, ''):
                        try: defaults[campo] = Decimal(str(valor).replace(',', '.'))
                        except: pass

                for campo in ['faltas', 'faltaspercent']:
                    valor = b.get(campo)
                    if valor not in (None, ''):
                        try: defaults[campo] = int(float(valor))
                        except: pass

                defaults['status'] = aluno_data.get('situacao')
                Boletim.objects.update_or_create(
                    aluno_matricula=aluno, disciplina=disciplina,
                    turma_id=turma.id, turma_ano=turma.ano, defaults=defaults
                )

def _processar_preview_planilha(request, contexto):
    arquivo = request.FILES['planilha']
    if arquivo.name.endswith('.xlsx'):
        wb = openpyxl.load_workbook(arquivo, data_only=True)
        sheet = wb.active
    else:
        wb = xlrd.open_workbook(file_contents=arquivo.read())
        sheet = wb.sheet_by_index(0)

    curso_bruto = _get_cell_value(sheet, 2, 1) or ''
    turno_bruto = (_get_cell_value(sheet, 3, 1) or '').upper()
    ano_entrada = int(str(_get_cell_value(sheet, 3, 15)).split('.')[0])
    serie_bruta = str(_get_cell_value(sheet, 4, 15))

    match_serie = re.search(r'(\d)', serie_bruta)
    serie_digito = match_serie.group(1)
    ano_corrente = ano_entrada + (int(serie_digito) - 1)

    match_curso = re.search(r'EM\s(.*?)\s\(', curso_bruto)
    curso = match_curso.group(1).strip() if match_curso else 'Não identificado'

    turno = 'MATUTINO' if 'MATUTINO' in turno_bruto else 'VESPERTINO' if 'VESPERTINO' in turno_bruto else 'NOTURNO'

    contexto.update({'curso': curso, 'serie': f'{serie_digito}º', 'ano': ano_corrente, 'turno': turno})

    mapa_cod_curso = {'INFORMÁTICA': '5', 'ELETROTÉCNICA': '4', 'EDIFICAÇÕES': '2', 'SEGURANÇA DO TRABALHO': 'S'}
    mapa_cod_turno = {'MATUTINO': '1', 'VESPERTINO': '2', 'NOTURNO': '3'}

    contexto['turma_id'] = (mapa_cod_curso.get(curso.upper(), '?') + mapa_cod_turno.get(turno, '?') + serie_digito)

    disciplinas = []
    col = 3
    while True:
        nome = _get_cell_value(sheet, 6, col)
        if not nome: break
        disciplinas.append({'nome': str(nome).strip(), 'col': col})
        col += 11

    alunos = []
    row = 8
    while True:
        matricula = _get_cell_value(sheet, row, 1)
        nome = _get_cell_value(sheet, row, 2)
        if not matricula or not nome: break

        aluno = {'matricula': str(int(matricula)), 'nome': str(nome).strip(), 'situacao': _get_cell_value(sheet, row, col), 'boletins': []}
        for d in disciplinas:
            c = d['col']
            aluno['boletins'].append({
                'disciplina': d['nome'],
                'bimestre1': _get_cell_value(sheet, row, c),
                'bimestre2': _get_cell_value(sheet, row, c + 1),
                'recusem1': _get_cell_value(sheet, row, c + 2),
                'bimestre3': _get_cell_value(sheet, row, c + 3),
                'bimestre4': _get_cell_value(sheet, row, c + 4),
                'recusem2': _get_cell_value(sheet, row, c + 5),
                'recfinal': _get_cell_value(sheet, row, c + 7),
                'final': _get_cell_value(sheet, row, c + 8),
                'faltas': _get_cell_value(sheet, row, c + 9),
                'faltaspercent': _get_cell_value(sheet, row, c + 10),
            })
        alunos.append(aluno)
        row += 1

    contexto['alunos_dados'] = alunos
    request.session['dados_importacao'] = json.dumps({'header': contexto, 'alunos': alunos})

def _get_cell_value(sheet, row, col):
    if isinstance(sheet, openpyxl.worksheet.worksheet.Worksheet):
        return sheet.cell(row=row + 1, column=col + 1).value
    try: return sheet.cell_value(row, col)
    except: return None

def _normalize_str(s):
    if not s: return ""
    s = str(s).upper().strip()
    return "".join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')

# ======================================================
# ESTATÍSTICAS DO ALUNO (INDIVIDUAL)
# ======================================================

import matplotlib.pyplot as plt
import io
import base64
from django.db.models import Avg
from django.shortcuts import render, get_object_or_404
# Importe seus models aqui (Aluno, Boletim, etc)

def estatisticas_aluno(request, matricula):
    aluno = get_object_or_404(Aluno, matricula=matricula)
    boletins = Boletim.objects.filter(aluno_matricula=aluno)

    if not boletins.exists():
        return render(request, 'dashboard_app/estatistica_aluno.html', {'aluno': aluno, 'erro': 'Sem dados suficientes.'})

    # ================= CONFIGURAÇÃO DE ESTILO GLOBAL (Dark/Neon) =================
    # Definindo as cores do tema "Preto & Rosa"
    bg_color = '#15151a'      # Mesma cor do card no CSS
    text_color = '#ffffff'    # Texto branco
    accent_color = '#ff2d95'  # Rosa Neon
    grid_color = '#333333'    # Cinza escuro para linhas de grade

    plt.rcParams.update({
        'figure.facecolor': bg_color,
        'axes.facecolor': bg_color,
        'axes.edgecolor': grid_color,
        'axes.labelcolor': text_color,
        'xtick.color': text_color,
        'ytick.color': text_color,
        'text.color': text_color,
        'grid.color': grid_color,
        'grid.alpha': 0.3,
        'font.size': 10
    })

    # --- GRÁFICO 1: EVOLUÇÃO POR ANO (Linha Neon) ---
    stats_ano = boletins.values('turma_ano').annotate(media=Avg('final')).order_by('turma_ano')
    anos = [str(s['turma_ano']) for s in stats_ano]
    medias_ano = [float(s['media'] or 0) for s in stats_ano]

    plt.figure(figsize=(8, 4.5)) # Levemente mais largo
    # Plotagem da linha com brilho
    plt.plot(anos, medias_ano, marker='o', color=accent_color, linewidth=3, markersize=8, markerfacecolor='white')
    # Preenchimento embaixo da linha (efeito glow)
    plt.fill_between(anos, medias_ano, color=accent_color, alpha=0.15)
    
    plt.title('Evolução da Média Anual', fontsize=12, fontweight='bold', pad=15)
    plt.ylim(0, 10.5)
    plt.grid(True, linestyle='--', alpha=0.2)
    
    # Remove bordas superior e direita para visual mais limpo
    plt.gca().spines['top'].set_visible(False)
    plt.gca().spines['right'].set_visible(False)
    
    buf = io.BytesIO()
    plt.savefig(buf, format='png', bbox_inches='tight', facecolor=bg_color)
    grafico_ano = base64.b64encode(buf.getvalue()).decode('utf-8')
    plt.close()

    # --- GRÁFICO 2: DESEMPENHO POR MATÉRIA (Barras Horizontais) ---
    stats_disc = boletins.values('disciplina__descricao').annotate(media=Avg('final')).order_by('-media')[:8]
    # Encurta nomes muito longos para caber no gráfico
    discs = [(d['disciplina__descricao'][:15] + '...') if len(d['disciplina__descricao']) > 15 else d['disciplina__descricao'] for d in stats_disc]
    medias_disc = [float(d['media'] or 0) for d in stats_disc]

    plt.figure(figsize=(8, 4.5))
    # Barras em rosa
    bars = plt.barh(discs, medias_disc, color=accent_color, alpha=0.8, height=0.6)
    
    plt.title('Top Disciplinas', fontsize=12, fontweight='bold', pad=15)
    plt.xlim(0, 10.5)
    plt.gca().invert_yaxis() # Maior média no topo
    
    # Remove bordas
    plt.gca().spines['top'].set_visible(False)
    plt.gca().spines['right'].set_visible(False)
    plt.gca().spines['bottom'].set_visible(False)
    plt.gca().spines['left'].set_visible(False)
    
    # Adiciona o valor da nota na frente da barra (visual clean)
    for bar in bars:
        width = bar.get_width()
        plt.text(width + 0.2, bar.get_y() + bar.get_height()/2, 
                 f'{width:.1f}', va='center', color=text_color, fontsize=9, fontweight='bold')

    buf = io.BytesIO()
    plt.savefig(buf, format='png', bbox_inches='tight', facecolor=bg_color)
    grafico_disc = base64.b64encode(buf.getvalue()).decode('utf-8')
    plt.close()

    # --- GRÁFICO 3: PROGRESSO BIMESTRAL (Barras Verticais) ---
    # Nota: Este gráfico existe no Python, mas certifique-se de ter adicionado o slot para ele no HTML se quiser exibir
    ultimo_ano_obj = stats_ano.last()
    
    # Verifica se existe último ano antes de tentar plotar
    if ultimo_ano_obj:
        ultimo_ano = ultimo_ano_obj['turma_ano']
        stats_bim = boletins.filter(turma_ano=ultimo_ano).aggregate(
            b1=Avg('bimestre1'), b2=Avg('bimestre2'), b3=Avg('bimestre3'), b4=Avg('bimestre4')
        )
        labels_bim = ['1º Bi', '2º Bi', '3º Bi', '4º Bi']
        valores_bim = [float(stats_bim['b1'] or 0), float(stats_bim['b2'] or 0), 
                       float(stats_bim['b3'] or 0), float(stats_bim['b4'] or 0)]

        plt.figure(figsize=(8, 4.5))
        # Barras verticais
        bars_bim = plt.bar(labels_bim, valores_bim, color=accent_color, alpha=0.9, width=0.5)
        
        plt.title(f'Desempenho Bimestral ({ultimo_ano})', fontsize=12, fontweight='bold', pad=15)
        plt.ylim(0, 10.5)
        plt.grid(axis='y', linestyle='--', alpha=0.2)
        
        plt.gca().spines['top'].set_visible(False)
        plt.gca().spines['right'].set_visible(False)
        plt.gca().spines['left'].set_visible(False)

        # Valor em cima da barra
        for bar in bars_bim:
            height = bar.get_height()
            plt.text(bar.get_x() + bar.get_width()/2., height + 0.2,
                     f'{height:.1f}', ha='center', va='bottom', color=text_color, fontweight='bold')

        buf = io.BytesIO()
        plt.savefig(buf, format='png', bbox_inches='tight', facecolor=bg_color)
        grafico_bimestre = base64.b64encode(buf.getvalue()).decode('utf-8')
        plt.close()
    else:
        grafico_bimestre = None

    return render(request, 'dashboard_app/estatistica_aluno.html', {
        'aluno': aluno,
        'grafico_ano': grafico_ano,
        'grafico_disc': grafico_disc,
        'grafico_bimestre': grafico_bimestre
    })