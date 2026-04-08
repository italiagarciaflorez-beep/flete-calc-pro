# ui.py

import customtkinter as ctk
from tkinter import ttk, filedialog
import threading
import pandas as pd
from data_access import get_data_sources
from logic import FreightCalculator

ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")

class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        
        self.title("FleteCalc Pro v1.0")
        self.geometry("1200x750")

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)
        
        # --- Variables de estado ---
        self.prorateo_data = pd.DataFrame()
        self.df_seguimiento = None
        self.df_wk = None
        self.df_tarifas = None
        
        # --- FRAME DE ENTRADA ---
        self.input_frame = ctk.CTkFrame(self)
        self.input_frame.grid(row=0, column=0, padx=10, pady=10, sticky="ew")
        self.input_frame.grid_columnconfigure(1, weight=1)
        
        self.label_expo = ctk.CTkLabel(self.input_frame, text="Número de Exportación:")
        self.label_expo.grid(row=0, column=0, padx=10, pady=10)
        
        self.entry_expo = ctk.CTkEntry(self.input_frame, placeholder_text="Ej: 331")
        self.entry_expo.grid(row=0, column=1, padx=10, pady=10, sticky="ew")
        
        self.button_calculate = ctk.CTkButton(self.input_frame, text="Calcular Flete", command=self.start_calculation_thread)
        self.button_calculate.grid(row=0, column=2, padx=10, pady=10)
        
        # --- FRAME DE RESUMEN ---
        self.summary_frame = ctk.CTkFrame(self)
        self.summary_frame.grid(row=1, column=0, padx=10, pady=5, sticky="ew")
        self.summary_frame.grid_columnconfigure((0, 1, 2), weight=1)

        self.summary_labels = {
            "Peso Real Total": ctk.CTkLabel(self.summary_frame, text="Peso Real: - Kg"),
            "Peso Volumétrico": ctk.CTkLabel(self.summary_frame, text="Peso Volumétrico: - Kg"),
            "Peso Tasable": ctk.CTkLabel(self.summary_frame, text="Peso Tasable: - Kg", font=ctk.CTkFont(weight="bold")),
            "Agente / Aerolínea": ctk.CTkLabel(self.summary_frame, text="Agente: -"),
            "Tarifa Aplicada": ctk.CTkLabel(self.summary_frame, text="Tarifa: $ - / Kg"),
            "Costo Fijo": ctk.CTkLabel(self.summary_frame, text="Costo Fijo: $ -"),
        }
        
        self.summary_labels["Peso Real Total"].grid(row=0, column=0, padx=5, pady=2, sticky="w")
        self.summary_labels["Peso Volumétrico"].grid(row=0, column=1, padx=5, pady=2, sticky="w")
        self.summary_labels["Peso Tasable"].grid(row=0, column=2, padx=5, pady=2, sticky="w")
        self.summary_labels["Agente / Aerolínea"].grid(row=1, column=0, padx=5, pady=2, sticky="w")
        self.summary_labels["Tarifa Aplicada"].grid(row=1, column=1, padx=5, pady=2, sticky="w")
        self.summary_labels["Costo Fijo"].grid(row=1, column=2, padx=5, pady=2, sticky="w")
        
        self.flete_total_label = ctk.CTkLabel(self.summary_frame, text="VALOR TOTAL FLETE: USD $ -", font=ctk.CTkFont(size=20, weight="bold"), text_color="#4CAF50")
        self.flete_total_label.grid(row=2, column=0, columnspan=3, padx=10, pady=10)

        # --- FRAME DE LA TABLA ---
        self.table_frame = ctk.CTkFrame(self)
        self.table_frame.grid(row=2, column=0, padx=10, pady=10, sticky="nsew")
        self.table_frame.grid_rowconfigure(0, weight=1)
        self.table_frame.grid_columnconfigure(0, weight=1)
        
        self.tree = ttk.Treeview(self.table_frame, show="headings")
        self.tree.grid(row=0, column=0, sticky="nsew")

        # Scrollbars
        vsb = ttk.Scrollbar(self.table_frame, orient="vertical", command=self.tree.yview)
        vsb.grid(row=0, column=1, sticky='ns')
        self.tree.configure(yscrollcommand=vsb.set)
        
        hsb = ttk.Scrollbar(self.table_frame, orient="horizontal", command=self.tree.xview)
        hsb.grid(row=1, column=0, sticky='ew')
        self.tree.configure(xscrollcommand=hsb.set)

        # --- FRAME DE ACCIONES Y ESTADO ---
        self.bottom_frame = ctk.CTkFrame(self)
        self.bottom_frame.grid(row=3, column=0, padx=10, pady=10, sticky="ew")
        self.bottom_frame.grid_columnconfigure(0, weight=1)

        self.status_label = ctk.CTkLabel(self.bottom_frame, text="Listo. Ingrese un número de exportación.")
        self.status_label.grid(row=0, column=0, padx=10, pady=5, sticky="w")
        
        self.export_button = ctk.CTkButton(self.bottom_frame, text="Exportar a Excel", command=self.export_to_excel, state="disabled")
        self.export_button.grid(row=0, column=1, padx=10, pady=5)
        
        # Cargar datos iniciales en un hilo para no congelar la UI al abrir
        threading.Thread(target=self.load_initial_data, daemon=True).start()

    def load_initial_data(self):
        self.status_label.configure(text="Cargando datos maestros de SharePoint... Por favor espere.")
        try:
            self.df_seguimiento, self.df_wk, self.df_tarifas = get_data_sources()
            self.status_label.configure(text="Datos cargados. Listo para calcular.")
        except Exception as e:
            self.status_label.configure(text=f"Error al cargar datos: {e}", text_color="red")


    def start_calculation_thread(self):
        expo_id_str = self.entry_expo.get()
        if not expo_id_str.isdigit():
            self.status_label.configure(text="Error: Ingrese un número de exportación válido.", text_color="red")
            return
            
        self.button_calculate.configure(state="disabled")
        self.export_button.configure(state="disabled")
        self.status_label.configure(text=f"Calculando para exportación {expo_id_str}...", text_color="white")
        
        # Iniciar el cálculo en un hilo separado
        calc_thread = threading.Thread(target=self.run_calculation, args=(int(expo_id_str),), daemon=True)
        calc_thread.start()

    def run_calculation(self, export_id):
        try:
            if self.df_seguimiento is None:
                raise ConnectionError("Los datos maestros no se han cargado todavía.")
            
            calculator = FreightCalculator(self.df_seguimiento, self.df_wk, self.df_tarifas)
            summary, self.prorateo_data = calculator.run_all_steps(export_id)
            
            # Actualizar la UI desde el hilo principal
            self.after(0, self.update_ui_with_results, summary, self.prorateo_data)

        except Exception as e:
            self.after(0, self.show_error, str(e))

    def update_ui_with_results(self, summary, prorateo_df):
        # Actualizar cuadro de resumen
        self.summary_labels["Peso Real Total"].configure(text=f"Peso Real: {summary['Peso Real Total']:.2f} Kg")
        self.summary_labels["Peso Volumétrico"].configure(text=f"Peso Volumétrico: {summary['Peso Volumétrico']:.2f} Kg")
        self.summary_labels["Peso Tasable"].configure(text=f"Peso Tasable: {summary['Peso Tasable']:.2f} Kg")
        self.summary_labels["Agente / Aerolínea"].configure(text=f"Agente: {summary['Agente / Aerolínea']}")
        self.summary_labels["Tarifa Aplicada"].configure(text=f"Tarifa: $ {summary['Tarifa Aplicada']:.2f} / Kg")
        self.summary_labels["Costo Fijo"].configure(text=f"Costo Fijo: $ {summary['Costo Fijo']:.2f}")
        self.flete_total_label.configure(text=f"VALOR TOTAL FLETE: USD $ {summary['FLETE_TOTAL']:.2f}")

        # Actualizar tabla
        self.tree.delete(*self.tree.get_children())
        self.tree["column"] = list(prorateo_df.columns)
        self.tree["show"] = "headings"
        for col in self.tree["column"]:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=100, anchor='center') # Ajusta el ancho según necesidad

        # Formatear números para la visualización
        df_display = prorateo_df.copy()
        numeric_cols = df_display.select_dtypes(include=np.number).columns
        for col in numeric_cols:
            if "Proporcion" in col:
                df_display[col] = df_display[col].apply(lambda x: f"{x:.2%}" if isinstance(x, (int, float)) else x)
            else:
                 df_display[col] = df_display[col].apply(lambda x: f"{x:,.2f}" if isinstance(x, (int, float)) else x)

        for index, row in df_display.iterrows():
            self.tree.insert("", "end", values=list(row))

        self.status_label.configure(text=f"Cálculo completado para la exportación {self.entry_expo.get()}.", text_color="white")
        self.button_calculate.configure(state="normal")
        self.export_button.configure(state="normal")

    def show_error(self, message):
        self.status_label.configure(text=f"Error: {message}", text_color="red")
        self.button_calculate.configure(state="normal")

    def export_to_excel(self):
        if self.prorateo_data.empty:
            return
            
        file_path = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Archivos Excel", "*.xlsx"), ("Todos los archivos", "*.*")],
            title="Guardar Prorrateo de Flete",
            initialfile=f"Prorrateo_Exportacion_{self.entry_expo.get()}.xlsx"
        )
        if file_path:
            try:
                self.prorateo_data.to_excel(file_path, index=False, sheet_name="Prorrateo")
                self.status_label.configure(text=f"Archivo guardado exitosamente en {file_path}")
            except Exception as e:
                self.show_error(f"No se pudo guardar el archivo: {e}")