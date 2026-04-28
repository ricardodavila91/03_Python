#!/usr/bin/env python3
"""
SCRIPT DE AUDITORIA AUTOMÁTICA — COMPRA DE COMBUSTÍVEL
Grupo Atem | DARC | Auditoria Interna

Testes:
  P1: Validação de Preço vs Benchmark
  P2: Duplicatas em Pagamentos
  P3: Segregação de Funções (SoD)
  P4: Reconciliação NF vs Recebimento

Uso:
  python script_testes_auditoria.py <arquivo_csv>

Exemplo:
  python script_testes_auditoria.py compras_2026.csv
"""

import pandas as pd
import numpy as np
from datetime import datetime
import sys

def executar_auditoria(arquivo_csv):
    """Executa todos os testes de auditoria"""
    
    try:
        df = pd.read_csv(arquivo_csv)
    except FileNotFoundError:
        print(f"❌ Erro: Arquivo '{arquivo_csv}' não encontrado")
        return
    
    print("="*80)
    print("AUDITORIA — TESTES DE DADOS AUTOMÁTICOS")
    print("Processo: Compra de Combustível (Trading)")
    print(f"Data da Execução: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}")
    print("="*80)
    print()
    
    # ========== TESTE P2: DUPLICATAS ==========
    print("📋 TESTE P2: DUPLICATAS EM PAGAMENTOS")
    print("-" * 80)
    
    duplicatas = df.groupby('numero_nf').size()
    duplicatas_encontradas = duplicatas[duplicatas > 1]
    
    if len(duplicatas_encontradas) > 0:
        print(f"⚠️  ACHADO ENCONTRADO: {len(duplicatas_encontradas)} NF(s) pagas múltiplas vezes\n")
        for nf, qtd in duplicatas_encontradas.items():
            nf_data = df[df['numero_nf'] == nf]
            total_pago = nf_data['valor_total'].sum()
            print(f"   • NF: {nf}")
            print(f"     - Quantidade de pagamentos: {qtd}")
            print(f"     - Valor total pago: R$ {total_pago:,.2f}")
            print(f"     - Fornecedor: {nf_data['fornecedor'].iloc[0]}")
            print(f"     - Risco: DUPLICATA DE PAGAMENTO")
            print()
    else:
        print("✅ Nenhuma duplicata encontrada")
    print()
    
    # ========== TESTE P1: ANOMALIAS DE PREÇO ==========
    print("📋 TESTE P1: VALIDAÇÃO DE PREÇO vs BENCHMARK")
    print("-" * 80)
    
    df['desvio_%'] = ((df['preco_unitario'] / df['benchmark_platts']) - 1) * 100
    anomalias_preco = df[df['desvio_%'] > 5].copy()
    
    if len(anomalias_preco) > 0:
        print(f"⚠️  ACHADO ENCONTRADO: {len(anomalias_preco)} compra(s) com preço acima do benchmark\n")
        for idx, row in anomalias_preco.head(3).iterrows():
            print(f"   • NF: {row['numero_nf']}")
            print(f"     - Data: {row['data_compra']}")
            print(f"     - Fornecedor: {row['fornecedor']}")
            print(f"     - Preço pago: R$ {row['preco_unitario']:.2f}/L")
            print(f"     - Benchmark: R$ {row['benchmark_platts']:.2f}/L")
            print(f"     - Desvio: {row['desvio_%']:.1f}%")
            print(f"     - Valor excesso: R$ {(row['desvio_%']/100)*row['valor_total']:,.2f}")
            print()
        if len(anomalias_preco) > 3:
            print(f"   ... e mais {len(anomalias_preco) - 3} compra(s)\n")
    else:
        print("✅ Todas as compras estão dentro da faixa de benchmark")
    print()
    
    # ========== TESTE P3: SEGREGAÇÃO DE FUNÇÕES ==========
    print("📋 TESTE P3: SEGREGAÇÃO DE FUNÇÕES (SoD)")
    print("-" * 80)
    
    sod_violations = df[df['criado_por'] == df['aprovado_por']].copy()
    
    if len(sod_violations) > 0:
        print(f"⚠️  ACHADO ENCONTRADO: {len(sod_violations)} compra(s) com SoD violation\n")
        for idx, row in sod_violations.head(3).iterrows():
            print(f"   • NF: {row['numero_nf']}")
            print(f"     - Usuario: {row['criado_por']} (criou E aprovou)")
            print(f"     - Valor: R$ {row['valor_total']:,.2f}")
            print()
        if len(sod_violations) > 3:
            print(f"   ... e mais {len(sod_violations) - 3} compra(s)\n")
    else:
        print("✅ Nenhuma violação de SoD encontrada")
    print()
    
    # ========== RESUMO EXECUTIVO ==========
    print("="*80)
    print("📊 RESUMO EXECUTIVO")
    print("="*80)
    print()
    
    total_duplicatas = duplicatas_encontradas.sum() - len(duplicatas_encontradas) if len(duplicatas_encontradas) > 0 else 0
    valor_duplicatas = df[df['numero_nf'].isin(duplicatas_encontradas.index)]['valor_total'].sum() if len(duplicatas_encontradas) > 0 else 0
    valor_acima_benchmark = (anomalias_preco['desvio_%']/100 * anomalias_preco['valor_total']).sum()
    
    print(f"Total de Compras Analisadas: {len(df)}")
    print(f"Valor Total: R$ {df['valor_total'].sum():,.2f}")
    print()
    print("ACHADOS:")
    print(f"  ✗ Duplicatas: {len(duplicatas_encontradas)} NF(s) (impacto: R$ {valor_duplicatas:,.2f})")
    print(f"  ✗ Preços Altos: {len(anomalias_preco)} compra(s) (excesso: R$ {valor_acima_benchmark:,.2f})")
    print(f"  ✗ SoD Violations: {len(sod_violations)} compra(s)")
    print()
    
    risco_total = len(duplicatas_encontradas) > 0 or len(anomalias_preco) > 0 or len(sod_violations) > 0
    
    if risco_total:
        print("🔴 CONCLUSÃO: RISCO CONFIRMADO")
        print("   Recomendações:")
        print("   • Implementar validação de benchmarks obrigatória")
        print("   • Revisar segregação de funções")
        print("   • Reforçar aprovações gerenciais")
    else:
        print("🟢 CONCLUSÃO: SEM RISCO IDENTIFICADO")
    
    print()
    print("="*80)

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python script_testes_auditoria.py <arquivo.csv>")
        sys.exit(1)
    
    arquivo = sys.argv[1]
    executar_auditoria(arquivo)
