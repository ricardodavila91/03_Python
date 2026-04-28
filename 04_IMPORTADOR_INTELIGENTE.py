#!/usr/bin/env python3
"""
IMPORTADOR INTELIGENTE — AUDITORIA AUTOMÁTICA
Grupo Atem | DARC

Funciona com:
  • CSV (local ou remoto)
  • Excel (.xlsx, .xls)
  • Banco de Dados SQL (SQLite, PostgreSQL, MySQL)
  • APIs (com autenticação)

Uso:
  python 09_IMPORTADOR_INTELIGENTE.py --fonte csv --arquivo seu_arquivo.csv
  python 09_IMPORTADOR_INTELIGENTE.py --fonte excel --arquivo seu_arquivo.xlsx
  python 09_IMPORTADOR_INTELIGENTE.py --fonte sql --connection "sqlite:///seu_bd.db"
"""

import pandas as pd
import numpy as np
import sys
import argparse
from datetime import datetime
from pathlib import Path

class ImportadorAuditoria:
    """Importa dados de múltiplas fontes e roda testes"""
    
    def __init__(self, fonte_tipo, **kwargs):
        self.fonte_tipo = fonte_tipo
        self.df = None
        self.kwargs = kwargs
        self.testes_executados = {}
        
    def importar(self):
        """Importa dados conforme tipo de fonte"""
        print(f"📥 Importando dados de {self.fonte_tipo.upper()}...")
        
        if self.fonte_tipo == 'csv':
            self._importar_csv()
        elif self.fonte_tipo == 'excel':
            self._importar_excel()
        elif self.fonte_tipo == 'sql':
            self._importar_sql()
        elif self.fonte_tipo == 'api':
            self._importar_api()
        else:
            print(f"❌ Fonte '{self.fonte_tipo}' não reconhecida")
            return False
            
        print(f"✅ Importados {len(self.df)} registros")
        return True
    
    def _importar_csv(self):
        """Importa CSV local ou remoto"""
        arquivo = self.kwargs.get('arquivo')
        
        if arquivo.startswith('http'):
            # CSV remoto
            self.df = pd.read_csv(arquivo)
        else:
            # CSV local
            self.df = pd.read_csv(arquivo)
        
        self._validar_colunas()
    
    def _importar_excel(self):
        """Importa Excel (.xlsx, .xls)"""
        arquivo = self.kwargs.get('arquivo')
        sheet = self.kwargs.get('sheet', 0)
        
        self.df = pd.read_excel(arquivo, sheet_name=sheet)
        self._validar_colunas()
    
    def _importar_sql(self):
        """Importa dados de banco SQL"""
        from sqlalchemy import create_engine
        
        connection_string = self.kwargs.get('connection')
        query = self.kwargs.get('query', 'SELECT * FROM compras')
        
        try:
            engine = create_engine(connection_string)
            self.df = pd.read_sql(query, engine)
            self._validar_colunas()
        except Exception as e:
            print(f"❌ Erro ao conectar BD: {e}")
            return False
    
    def _importar_api(self):
        """Importa dados de API"""
        import requests
        
        url = self.kwargs.get('url')
        auth = self.kwargs.get('auth')
        
        try:
            headers = {}
            if auth:
                headers['Authorization'] = f"Bearer {auth}"
            
            response = requests.get(url, headers=headers)
            data = response.json()
            
            # Adaptar conforme estrutura da API
            if isinstance(data, list):
                self.df = pd.DataFrame(data)
            else:
                # Se API retorna {data: [...]}
                self.df = pd.DataFrame(data.get('data', []))
            
            self._validar_colunas()
        except Exception as e:
            print(f"❌ Erro ao chamar API: {e}")
            return False
    
    def _validar_colunas(self):
        """Valida se colunas necessárias existem"""
        colunas_necessarias = [
            'numero_nf', 'data_compra', 'fornecedor',
            'quantidade', 'preco_unitario', 'valor_total'
        ]
        
        colunas_faltantes = [c for c in colunas_necessarias if c not in self.df.columns]
        
        if colunas_faltantes:
            print(f"⚠️  Colunas faltantes: {colunas_faltantes}")
            print(f"    Colunas disponíveis: {list(self.df.columns)}")
            print("\n    DICA: Mapeie as colunas do seu ERP:")
            print("    numero_nf → [coluna do seu ERP]")
            print("    data_compra → [coluna do seu ERP]")
            print("    ... e assim por diante")
        else:
            print("✅ Todas as colunas necessárias encontradas")
    
    def rodar_testes(self):
        """Roda testes de auditoria nos dados importados"""
        print("\n" + "="*80)
        print("🔍 EXECUTANDO TESTES DE AUDITORIA")
        print("="*80 + "\n")
        
        # Teste 1: Duplicatas
        print("📋 TESTE 1: DUPLICATAS EM PAGAMENTOS")
        self._teste_duplicatas()
        
        # Teste 2: Preços anormais
        print("\n📋 TESTE 2: PREÇOS ACIMA DO BENCHMARK")
        self._teste_precos()
        
        # Teste 3: Segregação de funções
        if 'criado_por' in self.df.columns and 'aprovado_por' in self.df.columns:
            print("\n📋 TESTE 3: SEGREGAÇÃO DE FUNÇÕES")
            self._teste_sod()
        
        # Resumo
        self._resumo_executivo()
    
    def _teste_duplicatas(self):
        """Detecta pagamentos duplicados"""
        duplicatas = self.df.groupby('numero_nf').size()
        duplicatas_encontradas = duplicatas[duplicatas > 1]
        
        if len(duplicatas_encontradas) > 0:
            print(f"⚠️  {len(duplicatas_encontradas)} NF(s) pagas múltiplas vezes")
            for nf, qtd in duplicatas_encontradas.items():
                valor = self.df[self.df['numero_nf'] == nf]['valor_total'].sum()
                print(f"   • NF {nf}: {qtd} pagamentos (R$ {valor:,.2f})")
        else:
            print("✅ Nenhuma duplicata encontrada")
        
        self.testes_executados['duplicatas'] = len(duplicatas_encontradas)
    
    def _teste_precos(self):
        """Detecta preços anormalmente altos"""
        if 'benchmark_platts' in self.df.columns:
            self.df['desvio_%'] = ((self.df['preco_unitario'] / self.df['benchmark_platts']) - 1) * 100
            anomalias = self.df[self.df['desvio_%'] > 5]
        else:
            # Se não tiver benchmark, usa desvio padrão
            media_preco = self.df['preco_unitario'].mean()
            std_preco = self.df['preco_unitario'].std()
            anomalias = self.df[self.df['preco_unitario'] > media_preco + (2 * std_preco)]
        
        if len(anomalias) > 0:
            print(f"⚠️  {len(anomalias)} compra(s) com preço anormalmente alto")
            for idx, row in anomalias.head(3).iterrows():
                if 'desvio_%' in row:
                    print(f"   • NF {row['numero_nf']}: +{row['desvio_%']:.1f}% acima benchmark")
                else:
                    print(f"   • NF {row['numero_nf']}: R$ {row['preco_unitario']:.2f} (acima da média)")
        else:
            print("✅ Preços dentro do padrão")
        
        self.testes_executados['precos_altos'] = len(anomalias)
    
    def _teste_sod(self):
        """Detecta violações de segregação de funções"""
        sod_violations = self.df[self.df['criado_por'] == self.df['aprovado_por']]
        
        if len(sod_violations) > 0:
            print(f"⚠️  {len(sod_violations)} compra(s) com SoD violation")
            usuarios = sod_violations['criado_por'].unique()
            for user in usuarios[:3]:
                qtd = len(sod_violations[sod_violations['criado_por'] == user])
                print(f"   • {user}: {qtd} compra(s) criou+aprovou")
        else:
            print("✅ Segregação de funções adequada")
        
        self.testes_executados['sod'] = len(sod_violations)
    
    def _resumo_executivo(self):
        """Exibe resumo dos testes"""
        print("\n" + "="*80)
        print("📊 RESUMO EXECUTIVO")
        print("="*80)
        print(f"\nTotal de registros analisados: {len(self.df)}")
        print(f"Período: {self.df['data_compra'].min()} a {self.df['data_compra'].max()}")
        print(f"Valor total: R$ {self.df['valor_total'].sum():,.2f}")
        print("\nACHADOS:")
        print(f"  ✗ Duplicatas: {self.testes_executados.get('duplicatas', 0)}")
        print(f"  ✗ Preços altos: {self.testes_executados.get('precos_altos', 0)}")
        print(f"  ✗ SoD violations: {self.testes_executados.get('sod', 0)}")
        
        total_achados = sum(self.testes_executados.values())
        if total_achados > 0:
            print(f"\n🔴 RISCO CONFIRMADO ({total_achados} achado(s))")
        else:
            print("\n🟢 TESTES SEM ACHADOS")
        
        print("="*80)
    
    def exportar_resultado(self, arquivo_saida='resultado_auditoria.xlsx'):
        """Exporta resultado em Excel"""
        print(f"\n💾 Exportando resultado para {arquivo_saida}...")
        
        with pd.ExcelWriter(arquivo_saida) as writer:
            self.df.to_excel(writer, sheet_name='Dados_Completos', index=False)
            
            # Sheet com achados
            if 'desvio_%' in self.df.columns:
                anomalias = self.df[self.df['desvio_%'] > 5]
                anomalias.to_excel(writer, sheet_name='Precos_Altos', index=False)
            
            # Sheet com SoD
            if 'criado_por' in self.df.columns:
                sod = self.df[self.df['criado_por'] == self.df['aprovado_por']]
                sod.to_excel(writer, sheet_name='SoD_Violations', index=False)
        
        print(f"✅ Resultado salvo em {arquivo_saida}")


def main():
    """CLI para usar o importador"""
    parser = argparse.ArgumentParser(description='Importador de Auditoria')
    parser.add_argument('--fonte', required=True, choices=['csv', 'excel', 'sql', 'api'],
                       help='Tipo de fonte de dados')
    parser.add_argument('--arquivo', help='Caminho do arquivo (para CSV/Excel)')
    parser.add_argument('--sheet', default=0, help='Planilha (para Excel)')
    parser.add_argument('--connection', help='String de conexão (para SQL)')
    parser.add_argument('--query', help='Query SQL (para SQL)')
    parser.add_argument('--url', help='URL da API (para API)')
    parser.add_argument('--auth', help='Token de autenticação (para API)')
    parser.add_argument('--saida', default='resultado_auditoria.xlsx',
                       help='Arquivo de saída')
    
    args = parser.parse_args()
    
    # Validar argumentos
    if args.fonte in ['csv', 'excel'] and not args.arquivo:
        print("❌ Erro: --arquivo é necessário para CSV/Excel")
        return
    
    if args.fonte == 'sql' and not args.connection:
        print("❌ Erro: --connection é necessário para SQL")
        return
    
    if args.fonte == 'api' and not args.url:
        print("❌ Erro: --url é necessário para API")
        return
    
    # Criar importador
    kwargs = {k: v for k, v in vars(args).items() if v and k not in ['fonte', 'saida']}
    importador = ImportadorAuditoria(args.fonte, **kwargs)
    
    # Executar
    if importador.importar():
        importador.rodar_testes()
        importador.exportar_resultado(args.saida)
    else:
        print("❌ Falha ao importar dados")
        sys.exit(1)


if __name__ == '__main__':
    main()
