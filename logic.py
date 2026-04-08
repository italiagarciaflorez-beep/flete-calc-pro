# logic.py

import pandas as pd
import numpy as np
import re
import config

class FreightCalculator:
    def __init__(self, df_seguimiento, df_wk, df_tarifas):
        self.df_seguimiento = df_seguimiento
        self.df_wk = df_wk
        self.df_tarifas = df_tarifas
        self.summary = {}
        self.prorateo_df = pd.DataFrame()

    def _parse_expo_num(self, value):
        """Extrae el número de exportación entero del formato 'XXX.XX'."""
        try:
            return int(str(value).split('.')[0])
        except:
            return None

    def run_all_steps(self, export_id):
        """Ejecuta todos los pasos del cálculo para un ID de exportación dado."""
        # Paso 1: Consolidar Datos de la Exportación
        export_data = self.df_seguimiento[self.df_seguimiento['Expo'] == export_id].copy()
        if export_data.empty:
            raise ValueError(f"No se encontraron datos para la Exportación N° {export_id}.")

        peso_real_total = export_data['Peso'].sum()
        valor_exw_total = export_data['Valor EXW'].sum()
        cajas_data = export_data.groupby('Cajas').agg(
            Cantidad=('Cantidad', 'sum')
        ).reset_index()

        # Paso 2: Calcular el Peso Tasable
        total_volume_m3 = 0
        for index, row in cajas_data.iterrows():
            caja_desc = row['Cajas']
            cantidad = row['Cantidad']
            
            # Buscar dimensiones en nuestra configuración
            dims = None
            for key, value in config.BOX_DIMENSIONS.items():
                if key in caja_desc:
                    dims = value
                    break
            
            if dims:
                vol_unitario_m3 = (dims['l'] * dims['w'] * dims['h']) / 1_000_000
                total_volume_m3 += cantidad * vol_unitario_m3

        peso_volumetrico_total = total_volume_m3 * config.FACTOR_PESO_VOLUMETRICO
        peso_tasable = max(peso_real_total, peso_volumetrico_total)

        # Paso 3: Calcular el Flete Total
        self.df_wk['Expo_Num'] = self.df_wk['SEMANA # EXPO'].apply(self._parse_expo_num)
        cronograma_entry = self.df_wk[self.df_wk['Expo_Num'] == export_id]
        
        if cronograma_entry.empty:
            raise ValueError(f"No se encontró la exportación {export_id} en el cronograma.")
            
        agente_aerolinea = cronograma_entry.iloc[0]['RUTA- AEROLINEA']
        
        # Lógica para encontrar la tarifa correcta basada en el peso tasable
        # Asumimos que la columna de rangos se llama 'Rango Peso (Kg)' y la de agente 'Agente'
        tarifas_agente = self.df_tarifas[self.df_tarifas['Agente'] == agente_aerolinea].copy()
        tarifas_agente['Peso_Min'] = tarifas_agente['Rango Peso (Kg)'].apply(lambda x: float(re.findall(r'\d+', str(x))[0]) if re.findall(r'\d+', str(x)) else 0)
        
        # Filtra tarifas aplicables y ordena para encontrar la mejor
        tarifas_aplicables = tarifas_agente[tarifas_agente['Peso_Min'] <= peso_tasable].sort_values('Peso_Min', ascending=False)
        
        if tarifas_aplicables.empty:
            raise ValueError(f"No se encontró una tarifa para el agente '{agente_aerolinea}' y peso {peso_tasable} Kg.")
            
        tarifa_aplicada_row = tarifas_aplicables.iloc[0]
        tarifa_kg = tarifa_aplicada_row['Tarifa por Kg']
        costo_fijo = tarifa_aplicada_row['Costo Fijo (USD)']
        
        flete_total = (peso_tasable * tarifa_kg) + costo_fijo

        # Guardar resumen
        self.summary = {
            "Peso Real Total": peso_real_total,
            "Peso Volumétrico": peso_volumetrico_total,
            "Peso Tasable": peso_tasable,
            "Agente / Aerolínea": agente_aerolinea,
            "Tarifa Aplicada": tarifa_kg,
            "Costo Fijo": costo_fijo,
            "FLETE_TOTAL": flete_total
        }

        # Paso 4: Generar la Tabla de Prorrateo
        df_prorrateo = export_data.copy()
        df_prorrateo['Proporcion Por Valor'] = df_prorrateo['Valor EXW'] / valor_exw_total
        df_prorrateo['Servicio de Exportacion'] = config.SERVICIO_EXPORTACION_COST * df_prorrateo['Proporcion Por Valor']
        df_prorrateo['Valor FCA'] = df_prorrateo['Valor EXW'] + df_prorrateo['Servicio de Exportacion']
        df_prorrateo['FLETE'] = flete_total * df_prorrateo['Proporcion Por Valor']
        df_prorrateo['Valor CFR'] = df_prorrateo['Valor FCA'] + df_prorrateo['FLETE']
        df_prorrateo['SEGURO 0.025'] = df_prorrateo['Valor CFR'] * config.FACTOR_SEGURO
        df_prorrateo['TOTAL'] = df_prorrateo['Valor CFR'] + df_prorrateo['SEGURO 0.025']

        # Añadir fila de totales
        sum_cols = ['Cantidad', 'Peso', 'Valor EXW', 'Servicio de Exportacion', 'Valor FCA', 'FLETE', 'Valor CFR', 'SEGURO 0.025', 'TOTAL']
        totals = df_prorrateo[sum_cols].sum()
        totals['Factura'] = 'Total'
        
        # Convertir 'totals' a un DataFrame para poder concatenarlo
        totals_df = pd.DataFrame(totals).T
        df_final = pd.concat([df_prorrateo, totals_df], ignore_index=True)
        
        # Seleccionar y reordenar columnas para la tabla final
        self.prorateo_df = df_final[[
            'Expo', 'Marca', 'Campaña', 'Declaración', 'Pedido', 'Factura', 
            'Cantidad', 'Peso', 'Valor EXW', 'Proporcion Por Valor', 
            'Servicio de Exportacion', 'Valor FCA', 'FLETE', 'Valor CFR', 
            'SEGURO 0.025', 'TOTAL'
        ]].fillna('')
        
        return self.summary, self.prorateo_df