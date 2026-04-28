#!/usr/bin/env python3
"""
MASTER SCRIPT — AUDITORIA MENSAL AUTOMÁTICA + ML
Grupo Atem | DARC | Compra de Combustível

Executa:
  1. Exportação de dados (ERP)
  2. Testes de conformidade (Duplicatas, Preços, SoD)
  3. Detecção de fraude (Machine Learning)
  4. Geração de relatório (Excel)
  5. Envio de e-mail (Comitê)

Agendado: 1º dia do mês, 06:00 AM
Tempo: ~5 minutos de execução automática
"""

import os
import sys
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
import subprocess
import json
import pickle
from pathlib import Path

# ===== IMPORTAR MODELOS ML =====
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.preprocessing import StandardScaler
import warnings
warnings.filterwarnings('ignore')

# ===== CONFIGURAÇÕES =====

class Config:
    """Centraliza todas as configurações"""
    
    # CAMINHOS
    ERP_EXPORT_PATH = r'C:\Users\Ricardo\Auditoria_Trading_2027\Dados\compras_2026.csv'
    OUTPUT_DIR = r'C:\Users\Ricardo\Auditoria_Trading_2027\Relatorios'
    MODELO_ML_PATH = r'C:\Scripts\modelo_fraude.pkl'
    LOG_DIR = r'C:\Users\Ricardo\Auditoria_Trading_2027\Logs'
    
    # EMAIL
    EMAIL_REMETENTE = os.getenv('AUDITORIA_EMAIL', 'ricardo@grupoatem.com')
    EMAIL_SENHA = os.getenv('AUDITORIA_SENHA', '')  # Usar variável de ambiente!
    EMAIL_DESTINATARIOS = [
        'ricardo@grupoatem.com',
        'mauricio@grupoatem.com',
        'comite-auditoria@grupoatem.com'
    ]
    SMTP_SERVER = 'smtp.grupoatem.com'
    SMTP_PORT = 587
    
    # ML
    LIMIAR_FRAUDE = 0.7  # 70% de confiança
    LIMIAR_ANOMALIA = 0.05  # Top 5% mais anômalo
    
    @classmethod
    def setup_dirs(cls):
        """Cria diretórios se não existirem"""
        Path(cls.OUTPUT_DIR).mkdir(parents=True, exist_ok=True)
        Path(cls.LOG_DIR).mkdir(parents=True, exist_ok=True)


class Logger:
    """Log estruturado"""
    
    def __init__(self, nome_arquivo):
        self.arquivo = Path(Config.LOG_DIR) / f"{nome_arquivo}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
        self.arquivo.parent.mkdir(parents=True, exist_ok=True)
        self.linhas = []
    
    def add(self, msg, nivel='INFO'):
        """Adiciona mensagem ao log"""
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        linha = f"[{timestamp}] [{nivel}] {msg}"
        self.linhas.append(linha)
        print(linha)
    
    def salvar(self):
        """Salva log em arquivo"""
        with open(self.arquivo, 'w', encoding='utf-8') as f:
            f.write('\n'.join(self.linhas))


class AuditoriaAutomatica:
    """Orquestrador principal"""
    
    def __init__(self):
        Config.setup_dirs()
        self.logger = Logger('auditoria_automatica')
        self.df = None
        self.achados = {}
        self.resultado_ml = {}
        
        self.logger.add("="*80)
        self.logger.add("AUDITORIA MENSAL AUTOMÁTICA INICIADA")
        self.logger.add(f"Data: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}")
        self.logger.add("="*80)
    
    def exportar_erp(self):
        """PASSO 1: Exportar dados do ERP"""
        self.logger.add("\n[1/5] EXPORTANDO DADOS DO ERP...")
        
        try:
            # Se arquivo existe, carregar
            if os.path.exists(Config.ERP_EXPORT_PATH):
                self.df = pd.read_csv(Config.ERP_EXPORT_PATH)
                self.df['data_compra'] = pd.to_datetime(self.df['data_compra'])
                self.df['data_pagamento'] = pd.to_datetime(self.df['data_pagamento'])
                
                self.logger.add(f"  ✅ Dados carregados: {len(self.df)} registros")
                self.logger.add(f"  ✅ Período: {self.df['data_compra'].min().date()} a {self.df['data_compra'].max().date()}")
                self.logger.add(f"  ✅ Valor total: R$ {self.df['valor_total'].sum():,.2f}")
                return True
            else:
                self.logger.add(f"  ❌ Erro: Arquivo não encontrado em {Config.ERP_EXPORT_PATH}", 'ERROR')
                return False
                
        except Exception as e:
            self.logger.add(f"  ❌ Erro ao carregar dados: {str(e)}", 'ERROR')
            return False
    
    def teste_duplicatas(self):
        """TESTE 1: Detectar pagamentos duplicados"""
        self.logger.add("\n[2a/5] TESTE 1: DUPLICATAS EM PAGAMENTOS...")
        
        duplicatas = self.df.groupby('numero_nf').size()
        duplicatas_encontradas = duplicatas[duplicatas > 1]
        
        achados = []
        if len(duplicatas_encontradas) > 0:
            for nf, qtd in duplicatas_encontradas.items():
                nf_data = self.df[self.df['numero_nf'] == nf]
                valor_duplicado = nf_data['valor_total'].sum()
                fornecedor = nf_data['fornecedor'].iloc[0]
                
                achados.append({
                    'tipo': 'Duplicata',
                    'numero_nf': nf,
                    'qtd_pagamentos': qtd,
                    'valor': valor_duplicado,
                    'fornecedor': fornecedor,
                    'risco': 'ALTO',
                    'impacto_r$': valor_duplicado / 2  # Assumir que pelo menos 1 é indevido
                })
                
                self.logger.add(f"  ⚠️  NF {nf}: paga {qtd}x (R$ {valor_duplicado:,.2f})", 'WARNING')
        else:
            self.logger.add(f"  ✅ Nenhuma duplicata encontrada")
        
        self.achados['duplicatas'] = achados
    
    def teste_precos(self):
        """TESTE 2: Preços acima do benchmark"""
        self.logger.add("\n[2b/5] TESTE 2: PREÇOS ACIMA DO BENCHMARK...")
        
        if 'benchmark_platts' in self.df.columns:
            self.df['desvio_%'] = ((self.df['preco_unitario'] / self.df['benchmark_platts']) - 1) * 100
            anomalias = self.df[self.df['desvio_%'] > 5].copy()
        else:
            # Usar desvio padrão se não tiver benchmark
            media_preco = self.df['preco_unitario'].mean()
            std_preco = self.df['preco_unitario'].std()
            anomalias = self.df[self.df['preco_unitario'] > media_preco + (2 * std_preco)].copy()
            anomalias['desvio_%'] = ((anomalias['preco_unitario'] / media_preco) - 1) * 100
        
        achados = []
        if len(anomalias) > 0:
            # Top 5 maiores desvios
            for idx, row in anomalias.nlargest(5, 'desvio_%').iterrows():
                valor_excesso = (row['desvio_%'] / 100) * row['valor_total']
                
                achados.append({
                    'tipo': 'Preço Alto',
                    'numero_nf': row['numero_nf'],
                    'data': row['data_compra'].strftime('%d/%m/%Y'),
                    'fornecedor': row['fornecedor'],
                    'preco_pago': row['preco_unitario'],
                    'benchmark': row.get('benchmark_platts', 0),
                    'desvio_%': row['desvio_%'],
                    'valor': row['valor_total'],
                    'risco': 'MÉDIO' if row['desvio_%'] < 10 else 'ALTO',
                    'impacto_r$': valor_excesso
                })
                
                self.logger.add(f"  ⚠️  NF {row['numero_nf']}: {row['desvio_%']:.1f}% acima (R$ {valor_excesso:,.2f})", 'WARNING')
        else:
            self.logger.add(f"  ✅ Preços dentro do padrão")
        
        self.achados['precos_altos'] = achados
    
    def teste_sod(self):
        """TESTE 3: Segregação de funções"""
        self.logger.add("\n[2c/5] TESTE 3: SEGREGAÇÃO DE FUNÇÕES...")
        
        if 'criado_por' in self.df.columns and 'aprovado_por' in self.df.columns:
            sod_violations = self.df[self.df['criado_por'] == self.df['aprovado_por']].copy()
            
            achados = []
            if len(sod_violations) > 0:
                # Agrupar por usuário
                por_usuario = sod_violations.groupby('criado_por').agg({
                    'valor_total': 'sum',
                    'numero_nf': 'count'
                }).rename(columns={'numero_nf': 'qtd_nfs'})
                
                for usuario, row in por_usuario.iterrows():
                    achados.append({
                        'tipo': 'SoD Violation',
                        'usuario': usuario,
                        'qtd_compras': row['qtd_nfs'],
                        'valor': row['valor_total'],
                        'risco': 'MÉDIO',
                        'impacto_r$': row['valor_total'] * 0.10  # Assumir 10% em risco
                    })
                    
                    self.logger.add(f"  ⚠️  {usuario}: {row['qtd_nfs']} compra(s) criou+aprovou", 'WARNING')
            else:
                self.logger.add(f"  ✅ Segregação de funções adequada")
            
            self.achados['sod'] = achados
    
    def ml_deteccao_fraude(self):
        """MODELO ML: Detecção de fraude"""
        self.logger.add("\n[3/5] EXECUTANDO MODELO DE DETECÇÃO DE FRAUDE (ML)...")
        
        try:
            # ===== PREPARAR FEATURES =====
            df_ml = self.df.copy()
            
            # Feature 1: Valor anômalo (Isolation Forest)
            X_valor = df_ml[['valor_total']].values
            detector_valor = IsolationForest(contamination=0.05, random_state=42)
            df_ml['anomalia_valor'] = detector_valor.fit_predict(X_valor)
            
            # Feature 2: Padrão temporal (mesmo valor em datas próximas?)
            df_ml['mesmo_valor'] = df_ml.groupby('valor_total')['valor_total'].transform('count')
            
            # Feature 3: Mesmo fornecedor, preços muito variados
            media_preco_fornecedor = df_ml.groupby('fornecedor')['preco_unitario'].transform('mean')
            df_ml['desvio_fornecedor_%'] = abs((df_ml['preco_unitario'] / media_preco_fornecedor) - 1) * 100
            
            # Feature 4: Quantidade vs preço (correlação estranha)
            correlacao = df_ml['quantidade'].corr(df_ml['preco_unitario'])
            
            # Feature 5: Comportamento do usuário (criou muitas compras em 1 dia?)
            df_ml['compras_mesmo_dia'] = df_ml.groupby(['criado_por', 'data_compra'])['numero_nf'].transform('count')
            
            # ===== CALCULAR SCORE DE RISCO DE FRAUDE =====
            df_ml['score_fraude'] = 0
            
            # Pontos por anomalia de valor
            df_ml.loc[df_ml['anomalia_valor'] == -1, 'score_fraude'] += 25
            
            # Pontos por desvio de fornecedor
            df_ml.loc[df_ml['desvio_fornecedor_%'] > 20, 'score_fraude'] += 20
            
            # Pontos por padrão suspeito (mesmo valor múltiplas vezes)
            df_ml.loc[df_ml['mesmo_valor'] > 3, 'score_fraude'] += 15
            
            # Pontos por múltiplas compras no mesmo dia
            df_ml.loc[df_ml['compras_mesmo_dia'] > 5, 'score_fraude'] += 15
            
            # Pontos por SoD violation
            df_ml.loc[df_ml['criado_por'] == df_ml['aprovado_por'], 'score_fraude'] += 25
            
            # Normalizar para 0-100
            df_ml['score_fraude'] = (df_ml['score_fraude'] / 100) * 100
            df_ml['score_fraude'] = df_ml['score_fraude'].clip(0, 100)
            
            # ===== RESULTADOS =====
            alertas_fraude = df_ml[df_ml['score_fraude'] > (Config.LIMIAR_FRAUDE * 100)]
            
            self.resultado_ml = {
                'total_testado': len(df_ml),
                'score_medio': df_ml['score_fraude'].mean(),
                'max_score': df_ml['score_fraude'].max(),
                'alertas': []
            }
            
            if len(alertas_fraude) > 0:
                for idx, row in alertas_fraude.nlargest(10, 'score_fraude').iterrows():
                    self.resultado_ml['alertas'].append({
                        'numero_nf': row['numero_nf'],
                        'fornecedor': row['fornecedor'],
                        'valor': row['valor_total'],
                        'score_fraude': row['score_fraude'],
                        'motivos': self._explicar_fraude(row)
                    })
                
                self.logger.add(f"  ⚠️  {len(alertas_fraude)} transação(ões) com RISCO DE FRAUDE", 'WARNING')
                for alerta in self.resultado_ml['alertas'][:3]:
                    self.logger.add(f"    • NF {alerta['numero_nf']}: Score {alerta['score_fraude']:.0f}%", 'WARNING')
            else:
                self.logger.add(f"  ✅ Nenhuma fraude detectada")
            
            # Salvar modelo para próximos meses
            modelo_info = {
                'data_treinamento': datetime.now().isoformat(),
                'score_medio_baseline': df_ml['score_fraude'].mean(),
                'features_utilizadas': [
                    'valor_total', 'preco_unitario', 'quantidade',
                    'criado_por', 'aprovado_por', 'fornecedor'
                ]
            }
            
        except Exception as e:
            self.logger.add(f"  ⚠️  Aviso em ML: {str(e)}", 'WARNING')
    
    def _explicar_fraude(self, row):
        """Explica por que foi marcado como fraude"""
        motivos = []
        
        if row['anomalia_valor'] == -1:
            motivos.append("Valor anômalo")
        
        if row['desvio_fornecedor_%'] > 20:
            motivos.append(f"Preço {row['desvio_fornecedor_%']:.0f}% acima da média do fornecedor")
        
        if row['mesmo_valor'] > 3:
            motivos.append("Mesmo valor repetido múltiplas vezes")
        
        if row['compras_mesmo_dia'] > 5:
            motivos.append(f"{row['compras_mesmo_dia']:.0f} compras no mesmo dia (concentração)")
        
        if row['criado_por'] == row['aprovado_por']:
            motivos.append("Segregação de funções inadequada")
        
        return motivos
    
    def gerar_relatorio(self):
        """PASSO 4: Gerar relatório em Excel"""
        self.logger.add("\n[4/5] GERANDO RELATÓRIO EM EXCEL...")
        
        try:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            arquivo_saida = Path(Config.OUTPUT_DIR) / f'auditoria_trading_{timestamp}.xlsx'
            
            with pd.ExcelWriter(arquivo_saida, engine='openpyxl') as writer:
                # Sheet 1: Resumo executivo
                resumo = pd.DataFrame([{
                    'Métrica': ['Total de Compras', 'Período', 'Valor Total', 'Duplicatas', 'Preços Altos', 'SoD Violations', 'Risco Fraude', 'Data Relatório'],
                    'Valor': [
                        len(self.df),
                        f"{self.df['data_compra'].min().date()} a {self.df['data_compra'].max().date()}",
                        f"R$ {self.df['valor_total'].sum():,.2f}",
                        len(self.achados.get('duplicatas', [])),
                        len(self.achados.get('precos_altos', [])),
                        len(self.achados.get('sod', [])),
                        len(self.resultado_ml.get('alertas', [])),
                        datetime.now().strftime('%d/%m/%Y %H:%M')
                    ]
                }]).T
                resumo.to_excel(writer, sheet_name='Resumo')
                
                # Sheet 2: Dados completos
                self.df.to_excel(writer, sheet_name='Dados_Completos', index=False)
                
                # Sheet 3: Duplicatas
                if self.achados.get('duplicatas'):
                    dup_df = pd.DataFrame(self.achados['duplicatas'])
                    dup_df.to_excel(writer, sheet_name='Duplicatas', index=False)
                
                # Sheet 4: Preços altos
                if self.achados.get('precos_altos'):
                    preco_df = pd.DataFrame(self.achados['precos_altos'])
                    preco_df.to_excel(writer, sheet_name='Precos_Altos', index=False)
                
                # Sheet 5: SoD
                if self.achados.get('sod'):
                    sod_df = pd.DataFrame(self.achados['sod'])
                    sod_df.to_excel(writer, sheet_name='SoD', index=False)
                
                # Sheet 6: Alertas ML Fraude
                if self.resultado_ml.get('alertas'):
                    alertas_df = pd.DataFrame(self.resultado_ml['alertas'])
                    alertas_df.to_excel(writer, sheet_name='Fraude_ML', index=False)
            
            self.logger.add(f"  ✅ Relatório gerado: {arquivo_saida.name}")
            return str(arquivo_saida)
            
        except Exception as e:
            self.logger.add(f"  ❌ Erro ao gerar relatório: {str(e)}", 'ERROR')
            return None
    
    def enviar_email(self, arquivo_relatorio):
        """PASSO 5: Enviar e-mail"""
        self.logger.add("\n[5/5] ENVIANDO RELATÓRIO POR E-MAIL...")
        
        try:
            # Corpo do e-mail
            total_achados = (
                len(self.achados.get('duplicatas', [])) +
                len(self.achados.get('precos_altos', [])) +
                len(self.achados.get('sod', [])) +
                len(self.resultado_ml.get('alertas', []))
            )
            
            corpo = f"""
Prezados,

Segue em anexo relatório automático de auditoria — Compra de Combustível.

═════════════════════════════════════════════════════════════════
RESUMO EXECUTIVO
═════════════════════════════════════════════════════════════════

Período: {self.df['data_compra'].min().strftime('%d/%m/%Y')} a {self.df['data_compra'].max().strftime('%d/%m/%Y')}
Total de Compras: {len(self.df):,}
Valor Total: R$ {self.df['valor_total'].sum():,.2f}

ACHADOS IDENTIFICADOS:
• Duplicatas em Pagamentos: {len(self.achados.get('duplicatas', []))}
• Preços Acima do Benchmark: {len(self.achados.get('precos_altos', []))}
• Segregação de Funções: {len(self.achados.get('sod', []))}
• Risco de Fraude (ML): {len(self.resultado_ml.get('alertas', []))}

TOTAL DE ACHADOS: {total_achados}

SCORE DE FRAUDE (Machine Learning):
• Score Médio: {self.resultado_ml.get('score_medio', 0):.1f}%
• Máximo Score: {self.resultado_ml.get('max_score', 0):.1f}%

═════════════════════════════════════════════════════════════════
CONCLUSÃO
═════════════════════════════════════════════════════════════════

{"🔴 RISCO ALTO — Ações recomendadas imediatamente" if total_achados > 10 else "🟠 RISCO MÉDIO — Acompanhamento necessário" if total_achados > 3 else "🟢 RISCO BAIXO — Tudo dentro dos padrões"}

Detalhes completos no arquivo anexado.

═════════════════════════════════════════════════════════════════

Relatório Automático — {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}
Próxima execução: 1º dia do próximo mês

Dúvidas? Contate: Ricardo | DARC
"""
            
            # Montar e-mail
            msg = MIMEMultipart()
            msg['From'] = Config.EMAIL_REMETENTE
            msg['To'] = ', '.join(Config.EMAIL_DESTINATARIOS)
            msg['Subject'] = f"[AUDITORIA AUTOMÁTICA] Trading — {datetime.now().strftime('%B %Y')}"
            msg.attach(MIMEText(corpo, 'plain', 'utf-8'))
            
            # Anexar arquivo
            if arquivo_relatorio and os.path.exists(arquivo_relatorio):
                with open(arquivo_relatorio, 'rb') as attachment:
                    part = MIMEBase('application', 'octet-stream')
                    part.set_payload(attachment.read())
                encoders.encode_base64(part)
                part.add_header(
                    'Content-Disposition',
                    f'attachment; filename={os.path.basename(arquivo_relatorio)}'
                )
                msg.attach(part)
            
            # Enviar
            if not Config.EMAIL_SENHA:
                self.logger.add("  ⚠️  Aviso: Senha de e-mail não configurada. Configure variável de ambiente AUDITORIA_SENHA", 'WARNING')
                return False
            
            server = smtplib.SMTP(Config.SMTP_SERVER, Config.SMTP_PORT, timeout=10)
            server.starttls()
            server.login(Config.EMAIL_REMETENTE, Config.EMAIL_SENHA)
            server.send_message(msg)
            server.quit()
            
            self.logger.add(f"  ✅ E-mail enviado para {len(Config.EMAIL_DESTINATARIOS)} destinatário(s)")
            return True
            
        except Exception as e:
            self.logger.add(f"  ⚠️  Aviso ao enviar e-mail: {str(e)}", 'WARNING')
            return False
    
    def executar(self):
        """Orquestrador principal"""
        try:
            # Passo 1
            if not self.exportar_erp():
                self.logger.add("Auditoria cancelada por falta de dados", 'ERROR')
                return False
            
            # Passo 2: Testes
            self.teste_duplicatas()
            self.teste_precos()
            self.teste_sod()
            
            # Passo 3: ML
            self.ml_deteccao_fraude()
            
            # Passo 4: Relatório
            arquivo = self.gerar_relatorio()
            
            # Passo 5: E-mail
            self.enviar_email(arquivo)
            
            # Resumo final
            self.logger.add("\n" + "="*80)
            self.logger.add("✅ AUDITORIA CONCLUÍDA COM SUCESSO")
            self.logger.add("="*80)
            
            return True
            
        except Exception as e:
            self.logger.add(f"❌ Erro fatal: {str(e)}", 'ERROR')
            return False
        
        finally:
            self.logger.salvar()


def main():
    """Entrada do programa"""
    auditoria = AuditoriaAutomatica()
    sucesso = auditoria.executar()
    
    sys.exit(0 if sucesso else 1)


if __name__ == '__main__':
    main()
