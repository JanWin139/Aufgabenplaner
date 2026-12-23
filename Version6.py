import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import calendar
import pandas as pd
import os
from datetime import date, datetime, timedelta

# Deutsche Monatsnamen
DEUTSCHE_MONATE = {
    1: "Januar", 2: "Februar", 3: "März", 4: "April", 5: "Mai", 6: "Juni",
    7: "Juli", 8: "August", 9: "September", 10: "Oktober", 11: "November", 12: "Dezember"
}

# --- HILFSFUNKTIONEN FÜR DATENBANKEN ---
def safe_load_data(file, cols):
    if os.path.exists(file):
        try:
            df = pd.read_csv(file)
            for d_col in ["Datum", "Enddatum", "Res_Start", "Res_End"]:
                if d_col in df.columns:
                    df[d_col] = pd.to_datetime(df[d_col]).dt.date
                
            for col in cols:
                if col not in df.columns: 
                    if col == "Dauer":
                        df[col] = 1
                    elif col == "Enddatum":
                        df[col] = df["Datum"] if "Datum" in df.columns else None
                    else:
                        df[col] = ""
            return df[cols]
        except:
            return pd.DataFrame(columns=cols)
    return pd.DataFrame(columns=cols)

def safe_load_fz(file, cols):
    if os.path.exists(file):
        try:
            df = pd.read_csv(file)
            for col in cols:
                if col not in df.columns: df[col] = ""
            return df[cols]
        except:
            return pd.DataFrame(columns=cols)
    return pd.DataFrame(columns=cols)

def load_fahrbereiche():
    file = "fahrbereiche.txt"
    if os.path.exists(file):
        with open(file, "r", encoding="utf-8") as f:
            bereiche = [line.strip() for line in f.readlines() if line.strip()]
            if "Ersatz" not in bereiche:
                bereiche.append("Ersatz")
            return sorted(list(set(bereiche)))
    return ["Ersatz", "Standard", "Zentrale", "Aussendienst"]

def save_fahrbereich(neuer_bereich):
    bereiche = load_fahrbereiche()
    if neuer_bereich and neuer_bereich not in bereiche:
        with open("fahrbereiche.txt", "a", encoding="utf-8") as f:
            f.write(neuer_bereich + "\n")
        return True
    return False


class WerkstattApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Werkstatt Planer Pro")
        self.root.geometry("1250x850")
        
        self.db_file = "werkstatt_daten_desktop.csv"
        self.fz_sonnenschein_file = "fahrzeugmanagement_sonnenschein.csv"
        self.fz_privat_file = "fahrzeugmanagement_privat.csv"
        self.sonder_file = "sonderereignisse.csv"
        
        # NEU: Enddatum und Dauer in den Spalten für mehrtägige Aufträge
        self.auftrag_cols = ["Datum", "Enddatum", "Dauer", "Kunde", "Kennzeichen", "Fahrzeug", "Aufgabe", "Intensitaet", "Reserve", "Res_Start", "Res_End"]
        self.fz_cols = ["Kennzeichen", "Hersteller", "Modell", "Zweck", "Kunde"]
        self.sonder_cols = ["Datum", "Typ"]
        
        self.df = safe_load_data(self.db_file, self.auftrag_cols)
        self.df_sonnenschein = safe_load_fz(self.fz_sonnenschein_file, self.fz_cols)
        self.df_privat = safe_load_fz(self.fz_privat_file, self.fz_cols)
        self.df_sonder = safe_load_data(self.sonder_file, self.sonder_cols)
        
        self.selected_date = date.today()
        self.current_month = self.selected_date.month
        self.current_year = self.selected_date.year
        self.edit_index = None
        
        self.vorausgefuellt_fz = None

        self.main_canvas = tk.Canvas(self.root, highlightthickness=0)
        self.main_scrollbar = tk.Scrollbar(self.root, orient="vertical", command=self.main_canvas.yview)
        self.main_frame = tk.Frame(self.main_canvas)
        
        self.main_frame.bind(
            "<Configure>",
            lambda e: self.main_canvas.configure(scrollregion=self.main_canvas.bbox("all"))
        )
        self.canvas_window = self.main_canvas.create_window((0, 0), window=self.main_frame, anchor="nw")
        
        self.main_canvas.configure(yscrollcommand=self.main_scrollbar.set)
        
        self.main_scrollbar.pack(side="right", fill="y")
        self.main_canvas.pack(side="left", fill="both", expand=True)
        
        self.root.bind("<Configure>", self.on_window_resize)
        
        self.setup_ui()

    def on_window_resize(self, event):
        if event.widget == self.root:
            self.main_canvas.itemconfig(self.canvas_window, width=event.width - self.main_scrollbar.winfo_width())

    def get_auftraege_am_tag(self, d):
        """Hilfsfunktion: Gibt alle Aufträge zurück, die an einem bestimmten Tag laufen (auch mehrtägige)."""
        if self.df.empty:
            return pd.DataFrame(columns=self.auftrag_cols)
        
        def laeuft_am_tag(row):
            start = row["Datum"]
            end = row["Enddatum"] if pd.notna(row["Enddatum"]) and row["Enddatum"] else start
            if isinstance(start, (date, datetime)) and isinstance(end, (date, datetime)):
                return start <= d <= end
            return False

        return self.df[self.df.apply(laeuft_am_tag, axis=1)]

    def setup_ui(self):
        for w in self.main_frame.winfo_children(): w.destroy()
        
        top_bar = tk.Frame(self.main_frame)
        top_bar.pack(fill="x", pady=5, padx=20)
        
        tk.Button(top_bar, text=" < ", command=self.prev_month).pack(side=tk.LEFT)
        self.month_label = tk.Label(top_bar, text=f"{DEUTSCHE_MONATE[self.current_month]} {self.current_year}", font=("Arial", 14, "bold"), width=20)
        self.month_label.pack(side=tk.LEFT, expand=True)
        tk.Button(top_bar, text=" > ", command=self.next_month).pack(side=tk.LEFT)
        
        settings_btn = tk.Button(top_bar, text="⚙ Hauptmenü ▾", bg="#6c757d", fg="white", font=("Arial", 11, "bold"))
        settings_btn.pack(side=tk.RIGHT, padx=5)
        
        main_dropdown = tk.Menu(settings_btn, tearoff=0)
        main_dropdown.add_command(label="🔍 Kundensuche", command=self.open_customer_search)
        main_dropdown.add_command(label="🗑️ Alte Daten bereinigen", command=self.open_data_cleanup)
        main_dropdown.add_separator()
        
        sonder_menu = tk.Menu(main_dropdown, tearoff=0)
        sonder_menu.add_command(label="Urlaub eintragen", command=lambda: self.add_sonderereignis("Urlaub"))
        sonder_menu.add_command(label="Feiertag eintragen", command=lambda: self.add_sonderereignis("Feiertag"))
        sonder_menu.add_command(label="Schließung / Sonstiges", command=lambda: self.add_sonderereignis("Sonstiges"))
        main_dropdown.add_cascade(label="📅 Spezielle Tage", menu=sonder_menu)
        
        main_dropdown.add_separator()
        
        fuhrpark_menu = tk.Menu(main_dropdown, tearoff=0)
        fuhrpark_menu.add_command(label="Sonnenschein", command=lambda: self.open_fz_management("Sonnenschein"))
        fuhrpark_menu.add_command(label="Privat", command=lambda: self.open_fz_management("Privat"))
        main_dropdown.add_cascade(label="🚗 Fuhrpark-Management", menu=fuhrpark_menu)
        
        settings_btn.config(command=lambda: main_dropdown.tk_popup(settings_btn.winfo_rootx(), settings_btn.winfo_rooty() + settings_btn.winfo_height()))

        self.cal_container = tk.Frame(self.main_frame, height=230)
        self.cal_container.pack_propagate(False)
        self.cal_container.pack(fill="x", padx=20)
        self.cal_grid = tk.Frame(self.cal_container); self.cal_grid.pack()
        
        for i, d in enumerate(["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]):
            tk.Label(self.cal_grid, text=d, font=("Arial", 8, "bold"), width=14).grid(row=0, column=i)
        
        weeks = calendar.Calendar(0).monthdayscalendar(self.current_year, self.current_month)
        
        for r, week in enumerate(weeks):
            for c, day in enumerate(week):
                if day != 0:
                    curr_d = date(self.current_year, self.current_month, day)
                    color = self.get_day_color(curr_d)
                    
                    tag_sonder = self.df_sonnder_heute(curr_d)
                    
                    res_blocks = self.df[
                        (self.df["Res_Start"].notna()) & (self.df["Res_End"].notna()) & 
                        (self.df["Res_Start"] <= curr_d) & (self.df["Res_End"] >= curr_d) &
                        (self.df["Reserve"] != "")
                    ]
                    
                    btn_txt = str(day)
                    if tag_sonder:
                        btn_txt += f"\n[{tag_sonder}]"
                    elif not res_blocks.empty:
                        val = res_blocks.iloc[0]['Reserve']
                        btn_txt += f"\n[{val.split(' ')[0]}]"

                    tk.Button(self.cal_grid, text=btn_txt, bg=color, width=12, height=2, font=("Arial", 8),
                              command=lambda d=curr_d: self.select_date(d)).grid(row=r+1, column=c, padx=1, pady=1)

        self.detail_frame = tk.LabelFrame(self.main_frame, text=" Tagesdetails ", font=("Arial", 10, "bold"))
        self.detail_frame.pack(fill="both", expand=True, pady=5, padx=20)
        self.update_detail_view()

    def get_day_color(self, d):
        if not self.df_sonder[self.df_sonder["Datum"] == d].empty:
            return "#cce5ff"
            
        tag_data = self.get_auftraege_am_tag(d)
        total = pd.to_numeric(tag_data["Intensitaet"], errors='coerce').sum()
        if total == 0: return "#d4edda"
        return "#fff3cd" if total <= 6 else "#f8d7da"

    def df_sonnder_heute(self, d):
        match = self.df_sonder[self.df_sonder["Datum"] == d]
        if not match.empty:
            return str(match.iloc[0]["Typ"])
        return None

    def select_date(self, d):
        self.selected_date = d
        self.edit_index = None
        self.update_detail_view()

    def add_sonderereignis(self, standard_typ):
        typ = standard_typ
        if standard_typ == "Sonstiges":
            untertyp = simpledialog.askstring("Anderes Ereignis", "Bitte gib die Bezeichnung ein (z.B. Schulung, Feiertag):")
            if not untertyp: return
            typ = untertyp.strip()
            
        self.df_sonder = self.df_sonder[self.df_sonder["Datum"] != self.selected_date]
        new_row = {"Datum": self.selected_date, "Typ": typ}
        self.df_sonder = pd.concat([self.df_sonder, pd.DataFrame([new_row])], ignore_index=True)
        self.df_sonder.to_csv(self.sonder_file, index=False)
        self.setup_ui()

    def delete_sonderereignis(self):
        self.df_sonder = self.df_sonder[self.df_sonder["Datum"] != self.selected_date]
        self.df_sonder.to_csv(self.sonder_file, index=False)
        self.setup_ui()

    def get_verfuegbare_reservefahrzeuge(self):
        verfuegbar = ["- Kein Ersatzwagen -"]
        ziel_fahrzeuge = []
        
        for _, fz in self.df_privat.iterrows():
            if str(fz['Zweck']).strip().lower() == "ersatz":
                ziel_fahrzeuge.append(fz)
            
        for _, fz in self.df_sonnenschein.iterrows():
            if str(fz['Zweck']).strip().lower() == "ersatz":
                ziel_fahrzeuge.append(fz)
                
        for fz in ziel_fahrzeuge:
            fz_name = f"{fz['Hersteller']} {fz['Modell']} ({fz['Kennzeichen']})"
            blockiert = False
            for _, aufr in self.df.iterrows():
                if self.edit_index is not None and _ == self.edit_index:
                    continue
                if aufr["Reserve"] == fz_name and aufr["Res_Start"] and aufr["Res_End"]:
                    if aufr["Res_Start"] <= self.selected_date <= aufr["Res_End"]:
                        blockiert = True
                        break
            if not blockiert:
                verfuegbar.append(fz_name)
                
        return verfuegbar

    def get_belegte_reservefahrzeuge_am_tag(self):
        belegte = []
        for _, aufr in self.df.iterrows():
            if aufr["Reserve"] and aufr["Res_Start"] and aufr["Res_End"]:
                if aufr["Res_Start"] <= self.selected_date <= aufr["Res_End"]:
                    belegte.append(str(aufr["Reserve"]))
        return sorted(list(set(belegte)))

    def update_detail_view(self):
        for w in self.detail_frame.winfo_children(): w.destroy()
        ist_v = self.selected_date < date.today()
        
        tk.Label(self.detail_frame, text=f"Datum: {self.selected_date.strftime('%d.%m.%Y')}", font=("Arial", 11, "bold")).pack(pady=2)
        
        aktueller_sondertermin = self.df_sonnder_heute(self.selected_date)
        if aktueller_sondertermin:
            sf = tk.Frame(self.detail_frame, bg="#cce5ff", padx=10, pady=5, relief=tk.RIDGE, bd=1)
            sf.pack(fill="x", padx=15, pady=3)
            tk.Label(sf, text=f"ℹ️ Besonderer Tag an diesem Datum eingetragen: {aktueller_sondertermin.upper()}", 
                     font=("Arial", 10, "bold"), fg="#004085", bg="#cce5ff").pack(side=tk.LEFT)
            if not ist_v:
                tk.Button(sf, text="Eintrag entfernen", font=("Arial", 8, "bold"), bg="#dc3545", fg="white", 
                          command=self.delete_sonderereignis).pack(side=tk.RIGHT, padx=5)

        belegte_wagen = self.get_belegte_reservefahrzeuge_am_tag()
        if belegte_wagen:
            wagen_string = ", ".join(belegte_wagen)
            lbl_belegt = tk.Label(self.detail_frame, text=f"⚠️ Belegte Ersatzfahrzeuge: {wagen_string}", 
                                  font=("Arial", 10, "bold"), fg="#dc3545", bg="#f8d7da", padx=10, pady=4, relief=tk.RIDGE, bd=1)
            lbl_belegt.pack(fill="x", padx=15, pady=5)

        list_box = tk.Frame(self.detail_frame); list_box.pack(fill="x", padx=10, pady=5)
        tag_data = self.get_auftraege_am_tag(self.selected_date)
        
        if tag_data.empty:
            tk.Label(list_box, text="Keine Aufträge für diesen Tag vorhanden.", font=("Arial", 9, "italic"), fg="gray").pack(pady=5)
        else:
            for idx, row in tag_data.iterrows():
                f = tk.Frame(list_box, relief=tk.SUNKEN, bd=1); f.pack(fill="x", pady=2)
                r_info = ""
                if str(row['Reserve']) != "nan" and row['Reserve']:
                    start_str = row['Res_Start'].strftime('%d.%m') if row['Res_Start'] else "?"
                    end_str = row['Res_End'].strftime('%d.%m') if row['Res_End'] else "?"
                    r_info = f" | 🚗 Ersatz: {row['Reserve']} ({start_str}-{end_str})"
                    
                end_datum_str = row['Enddatum'].strftime('%d.%m.%Y') if pd.notna(row['Enddatum']) and row['Enddatum'] else row['Datum'].strftime('%d.%m.%Y')
                dauer_str = f" ({row['Dauer']} Tag{'e' if int(row['Dauer']) > 1 else ''}: bis {end_datum_str})" if int(row['Dauer']) > 1 else ""
                
                detail_text = f"Kunde: {row['Kunde']}{dauer_str} | KFZ: {row['Kennzeichen']} | Auto: {row['Fahrzeug']}{r_info} | Intensität: {row['Intensitaet']} | Aufgabe: {row['Aufgabe']}"
                tk.Label(f, text=detail_text, font=("Arial", 9), anchor="w", justify=tk.LEFT).pack(side=tk.LEFT, padx=5, pady=5)
                
                if not ist_v:
                    tk.Button(f, text="🗑", font=("Arial", 8), command=lambda i=idx: self.delete(i)).pack(side=tk.RIGHT, padx=2)
                    tk.Button(f, text="✏ Bearbeiten", font=("Arial", 8), command=lambda i=idx: self.start_edit(i)).pack(side=tk.RIGHT, padx=2)

        if not ist_v: self.draw_side_by_side_form()

    def update_enddatum_from_dauer(self, *args):
        """Berechnet automatisch das Enddatum, wenn die Dauer geändert wird."""
        try:
            dauer = int(self.entry_dauer.get().strip())
            if dauer < 1: dauer = 1
            start = datetime.strptime(self.entry_start_datum.get().strip(), "%d.%m.%Y").date()
            end = start + timedelta(days=dauer - 1)
            self.entry_end_datum.delete(0, tk.END)
            self.entry_end_datum.insert(0, end.strftime('%d.%m.%Y'))
        except:
            pass

    def update_dauer_from_enddatum(self, *args):
        """Berechnet automatisch die Dauer in Tagen, wenn das Enddatum geändert wird."""
        try:
            start = datetime.strptime(self.entry_start_datum.get().strip(), "%d.%m.%Y").date()
            end = datetime.strptime(self.entry_end_datum.get().strip(), "%d.%m.%Y").date()
            if end >= start:
                dauer = (end - start).days + 1
                self.entry_dauer.delete(0, tk.END)
                self.entry_dauer.insert(0, str(dauer))
        except:
            pass

    def draw_side_by_side_form(self):
        form_container = tk.Frame(self.detail_frame)
        form_container.pack(pady=5, fill="x", padx=20)
        
        left_col = tk.Frame(form_container); left_col.pack(side=tk.LEFT, padx=10)
        right_col = tk.Frame(form_container); right_col.pack(side=tk.LEFT, padx=10, fill="both", expand=True)
        
        self.entries = {}
        labels = ["Kunde:", "Kennzeichen:", "Fahrzeug:"]
        
        if self.vorausgefuellt_fz:
            defaults = [
                self.vorausgefuellt_fz["Kunde"],
                self.vorausgefuellt_fz["Kennzeichen"],
                self.vorausgefuellt_fz["Fahrzeug"],
                "- Kein Ersatzwagen -", self.selected_date.strftime('%d.%m.%Y'), self.selected_date.strftime('%d.%m.%Y'), ""
            ]
            self.vorausgefuellt_fz = None
            d_start_datum = self.selected_date.strftime('%d.%m.%Y')
            d_end_datum = self.selected_date.strftime('%d.%m.%Y')
            d_dauer = "1"
        else:
            defaults = ["", "", "", "- Kein Ersatzwagen -", self.selected_date.strftime('%d.%m.%Y'), self.selected_date.strftime('%d.%m.%Y'), ""]
            d_start_datum = self.selected_date.strftime('%d.%m.%Y')
            d_end_datum = self.selected_date.strftime('%d.%m.%Y')
            d_dauer = "1"
            
        d_int = 1
        
        if self.edit_index is not None and self.edit_index in self.df.index:
            r = self.df.loc[self.edit_index]
            defaults = [
                str(r['Kunde']), str(r['Kennzeichen']), str(r['Fahrzeug']), 
                str(r['Reserve']) if r['Reserve'] else "- Kein Ersatzwagen -",
                r['Res_Start'].strftime('%d.%m.%Y') if r['Res_Start'] else self.selected_date.strftime('%d.%m.%Y'),
                r['Res_End'].strftime('%d.%m.%Y') if r['Res_End'] else self.selected_date.strftime('%d.%m.%Y'),
                str(r['Aufgabe'])
            ]
            d_int = int(r['Intensitaet'])
            d_start_datum = r['Datum'].strftime('%d.%m.%Y') if isinstance(r['Datum'], (date, datetime)) else str(r['Datum'])
            d_end_datum = r['Enddatum'].strftime('%d.%m.%Y') if isinstance(r['Enddatum'], (date, datetime)) and r['Enddatum'] else d_start_datum
            d_dauer = str(r['Dauer']) if 'Dauer' in r and pd.notna(r['Dauer']) else "1"

        # Stamm-Eingabefelder (Kunde, Kennzeichen, Fahrzeug)
        for i, text in enumerate(labels):
            tk.Label(left_col, text=text, font=("Arial", 9)).grid(row=i, column=0, sticky="e", pady=2)
            e = tk.Entry(left_col, width=30, font=("Arial", 9))
            e.insert(0, defaults[i])
            e.grid(row=i, column=1, pady=2, padx=5)
            self.entries[text] = e

        # NEU: Auftragszeitraum & Dauer-Eingabefelder
        tk.Label(left_col, text="Auftrag Start (TT.MM.JJJJ):", font=("Arial", 9)).grid(row=3, column=0, sticky="e", pady=2)
        self.entry_start_datum = tk.Entry(left_col, width=15, font=("Arial", 9))
        self.entry_start_datum.insert(0, d_start_datum)
        self.entry_start_datum.grid(row=3, column=1, pady=2, padx=5, sticky="w")

        tk.Label(left_col, text="Dauer (Tage):", font=("Arial", 9, "bold")).grid(row=4, column=0, sticky="e", pady=2)
        self.entry_dauer = tk.Entry(left_col, width=10, font=("Arial", 9, "bold"))
        self.entry_dauer.insert(0, d_dauer)
        self.entry_dauer.grid(row=4, column=1, pady=2, padx=5, sticky="w")
        self.entry_dauer.bind("<KeyRelease>", self.update_enddatum_from_dauer)

        tk.Label(left_col, text="Auftrag Ende (TT.MM.JJJJ):", font=("Arial", 9)).grid(row=5, column=0, sticky="e", pady=2)
        self.entry_end_datum = tk.Entry(left_col, width=15, font=("Arial", 9))
        self.entry_end_datum.insert(0, d_end_datum)
        self.entry_end_datum.grid(row=5, column=1, pady=2, padx=5, sticky="w")
        self.entry_end_datum.bind("<KeyRelease>", self.update_dauer_from_enddatum)

        # Reservefahrzeuge
        tk.Label(left_col, text="Reservefahrzeug:", font=("Arial", 9)).grid(row=6, column=0, sticky="e", pady=2)
        opt_liste = self.get_verfuegbare_reservefahrzeuge()
        
        if defaults[3] != "- Kein Ersatzwagen -" and defaults[3] not in opt_liste:
            opt_liste.append(defaults[3])
            
        self.res_var = tk.StringVar(value=defaults[3])
        self.res_dropdown = ttk.OptionMenu(left_col, self.res_var, defaults[3], *opt_liste)
        self.res_dropdown.config(width=27)
        self.res_dropdown.grid(row=6, column=1, pady=2, padx=5, sticky="w")

        tk.Label(left_col, text="Ersatz belegt von:", font=("Arial", 9)).grid(row=7, column=0, sticky="e", pady=2)
        self.entry_start = tk.Entry(left_col, width=15, font=("Arial", 9))
        self.entry_start.insert(0, defaults[4])
        self.entry_start.grid(row=7, column=1, pady=2, padx=5, sticky="w")
        
        tk.Label(left_col, text="Ersatz belegt bis:", font=("Arial", 9)).grid(row=8, column=0, sticky="e", pady=2)
        self.entry_end = tk.Entry(left_col, width=15, font=("Arial", 9))
        self.entry_end.insert(0, defaults[5])
        self.entry_end.grid(row=8, column=1, pady=2, padx=5, sticky="w")

        self.scale = tk.Scale(left_col, from_=1, to=10, orient=tk.HORIZONTAL, length=150, font=("Arial", 8), label="Intensität pro Tag")
        self.scale.set(d_int); self.scale.grid(row=9, column=1, sticky="w", pady=5)

        tk.Label(right_col, text="Aufgaben texten:", font=("Arial", 9, "bold")).pack(anchor="w")
        self.txt_aufgabe = tk.Text(right_col, height=9, width=50, font=("Arial", 9))
        self.txt_aufgabe.insert("1.0", defaults[6])
        self.txt_aufgabe.pack(fill="both", expand=True)

        btn_frame = tk.Frame(self.detail_frame); btn_frame.pack(pady=5)
        btn_txt = "Änderungen speichern" if self.edit_index is not None else "Auftrag anlegen"
        tk.Button(btn_frame, text=btn_txt, bg="#28a745", fg="white", font=("Arial", 9, "bold"), width=25, command=self.save).pack(side=tk.LEFT, padx=5)
        if self.edit_index is not None:
            tk.Button(btn_frame, text="Abbrechen", command=self.cancel).pack(side=tk.LEFT)

    def save(self):
        k = self.entries["Kunde:"].get().strip()
        if not k: messagebox.showwarning("Achtung", "Kunde fehlt!"); return
        
        # Datums- und Dauer validieren
        try:
            auftrag_start = datetime.strptime(self.entry_start_datum.get().strip(), "%d.%m.%Y").date()
            auftrag_end = datetime.strptime(self.entry_end_datum.get().strip(), "%d.%m.%Y").date()
            dauer = int(self.entry_dauer.get().strip())
            
            if auftrag_end < auftrag_start:
                messagebox.showerror("Fehler", "Das Enddatum des Auftrags darf nicht vor dem Startdatum liegen!"); return
            if dauer < 1:
                messagebox.showerror("Fehler", "Die Dauer muss mindestens 1 Tag betragen!"); return
        except:
            messagebox.showerror("Fehler", "Ungültiges Datumsformat oder ungültige Dauer!"); return

        res_wahl = self.res_var.get()
        res_start = None
        res_end = None
        
        if res_wahl != "- Kein Ersatzwagen -":
            try:
                res_start = datetime.strptime(self.entry_start.get().strip(), "%d.%m.%Y").date()
                res_end = datetime.strptime(self.entry_end.get().strip(), "%d.%m.%Y").date()
                if res_start > res_end:
                    messagebox.showerror("Fehler", "Das Startdatum des Ersatzwagens darf nicht nach dem Enddatum liegen!"); return
            except:
                messagebox.showerror("Fehler", "Falsches Datumsformat für Ersatzwagen! Bitte TT.MM.JJJJ nutzen."); return
        else:
            res_wahl = ""
        
        new_data = {
            "Datum": auftrag_start, "Enddatum": auftrag_end, "Dauer": dauer,
            "Kunde": k, "Kennzeichen": self.entries["Kennzeichen:"].get(),
            "Fahrzeug": self.entries["Fahrzeug:"].get(), "Reserve": res_wahl,
            "Res_Start": res_start, "Res_End": res_end,
            "Aufgabe": self.txt_aufgabe.get("1.0", tk.END).strip(), "Intensitaet": int(self.scale.get())
        }
        
        if self.edit_index is not None: self.df.loc[self.edit_index] = new_data
        else: self.df = pd.concat([self.df, pd.DataFrame([new_data])], ignore_index=True)
            
        self.df.to_csv(self.db_file, index=False); self.edit_index = None; self.setup_ui()

    def delete(self, i):
        if messagebox.askyesno("Löschen", "Wirklich löschen?"):
            self.df = self.df.drop(i).reset_index(drop=True)
            self.df.to_csv(self.db_file, index=False); self.setup_ui()

    def start_edit(self, i): self.edit_index = i; self.update_detail_view()
    def cancel(self): self.edit_index = None; self.update_detail_view()
    def prev_month(self):
        self.current_month -= 1
        if self.current_month == 0: self.current_month = 12; self.current_year -= 1
        self.setup_ui()
    def next_month(self):
        self.current_month += 1
        if self.current_month == 13: self.current_month = 1; self.current_year += 1
        self.setup_ui()

    def open_customer_search(self):
        self.search_window = tk.Toplevel(self.root)
        self.search_window.title("Kundensuche & Historie")
        self.search_window.geometry("800x550")
        self.search_window.grab_set()

        top_frame = tk.Frame(self.search_window)
        top_frame.pack(fill="x", padx=15, pady=10)

        tk.Label(top_frame, text="Kundennamen eingeben (Filtert live):", font=("Arial", 10, "bold")).pack(side=tk.LEFT, padx=5)
        
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", self.update_search_results)
        
        search_entry = tk.Entry(top_frame, textvariable=self.search_var, width=35, font=("Arial", 10))
        search_entry.pack(side=tk.LEFT, padx=5)
        search_entry.focus_set()

        table_frame = tk.Frame(self.search_window)
        table_frame.pack(fill="both", expand=True, padx=15, pady=10)
        
        scrollbar = tk.Scrollbar(table_frame)
        scrollbar.pack(side=tk.RIGHT, fill="y")
        
        self.search_tree = ttk.Treeview(table_frame, columns=("datum", "dauer", "kunde", "kennzeichen", "fahrzeug", "aufgabe"), show="headings", yscrollcommand=scrollbar.set)
        self.search_tree.pack(fill="both", expand=True)
        scrollbar.config(command=self.search_tree.yview)
        
        self.search_tree.heading("datum", text="Datum (Start)")
        self.search_tree.heading("dauer", text="Dauer")
        self.search_tree.heading("kunde", text="Kunde")
        self.search_tree.heading("kennzeichen", text="Kennzeichen")
        self.search_tree.heading("fahrzeug", text="Fahrzeug")
        self.search_tree.heading("aufgabe", text="Aufgabe/Detail")
        
        self.search_tree.column("datum", width=90, anchor="center")
        self.search_tree.column("dauer", width=70, anchor="center")
        self.search_tree.column("kunde", width=120, anchor="w")
        self.search_tree.column("kennzeichen", width=100, anchor="center")
        self.search_tree.column("fahrzeug", width=130, anchor="w")
        self.search_tree.column("aufgabe", width=280, anchor="w")
        
        self.update_search_results()

    def update_search_results(self, *args):
        for item in self.search_tree.get_children():
            self.search_tree.delete(item)
            
        query = self.search_var.get().strip().lower()
        
        if not self.df.empty:
            sorted_df = self.df.sort_values(by="Datum", ascending=False)
        else:
            sorted_df = self.df

        for idx, row in sorted_df.iterrows():
            kunden_name = str(row["Kunde"]).strip()
            
            if not query or kunden_name.lower().startswith(query):
                datum_str = row["Datum"].strftime('%d.%m.%Y') if isinstance(row["Datum"], (date, datetime)) else str(row["Datum"])
                dauer_str = f"{row['Dauer']} Tag{'e' if int(row['Dauer']) > 1 else ''}" if 'Dauer' in row and pd.notna(row['Dauer']) else "1 Tag"
                self.search_tree.insert("", tk.END, values=(datum_str, dauer_str, kunden_name, row["Kennzeichen"], row["Fahrzeug"], row["Aufgabe"]))

    def open_data_cleanup(self):
        self.cleanup_window = tk.Toplevel(self.root)
        self.cleanup_window.title("Alte Modelldaten bereinigen")
        self.cleanup_window.geometry("450x250")
        self.cleanup_window.grab_set()

        tk.Label(self.cleanup_window, text="Wähle das Jahr und den Monat aus,\ndessen Daten unwiderruflich gelöscht werden sollen:", 
                 font=("Arial", 10, "bold"), justify=tk.CENTER).pack(pady=15)

        form_frame = tk.Frame(self.cleanup_window)
        form_frame.pack(pady=5)

        vorhandene_jahre = set()
        for d in self.df["Datum"]:
            if isinstance(d, (date, datetime)): vorhandene_jahre.add(d.year)
        for d in self.df_sonder["Datum"]:
            if isinstance(d, (date, datetime)): vorhandene_jahre.add(d.year)
        vorhandene_jahre.add(date.today().year)
        jahre_liste = sorted(list(vorhandene_jahre), reverse=True)

        tk.Label(form_frame, text="Jahr:", font=("Arial", 9)).grid(row=0, column=0, padx=5, sticky="e")
        self.cleanup_year_var = tk.StringVar(value=str(jahre_liste[0]))
        year_menu = ttk.OptionMenu(form_frame, self.cleanup_year_var, str(jahre_liste[0]), *[str(j) for j in jahre_liste])
        year_menu.config(width=12)
        year_menu.grid(row=0, column=1, padx=5, pady=5)

        tk.Label(form_frame, text="Monat:", font=("Arial", 9)).grid(row=1, column=0, padx=5, sticky="e")
        monats_optionen = [f"{m:02d} - {DEUTSCHE_MONATE[m]}" for m in range(1, 13)]
        akt_monat_str = f"{date.today().month:02d} - {DEUTSCHE_MONATE[date.today().month]}"
        self.cleanup_month_var = tk.StringVar(value=akt_monat_str)
        month_menu = ttk.OptionMenu(form_frame, self.cleanup_month_var, akt_monat_str, *monats_optionen)
        month_menu.config(width=18)
        month_menu.grid(row=1, column=1, padx=5, pady=5)

        btn_frame = tk.Frame(self.cleanup_window)
        btn_frame.pack(pady=20)

        tk.Button(btn_frame, text="Ausgewählten Monat löschen", bg="#dc3545", fg="white", font=("Arial", 9, "bold"),
                  command=self.execute_data_cleanup).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="Abbrechen", command=self.cleanup_window.destroy).pack(side=tk.LEFT, padx=5)

    def execute_data_cleanup(self):
        try:
            chosen_year = int(self.cleanup_year_var.get())
            chosen_month = int(self.cleanup_month_var.get().split(" - ")[0])
        except:
            messagebox.showerror("Fehler", "Auswahl ungültig."); return

        monat_name = DEUTSCHE_MONATE[chosen_month]
        
        bestaetigung = messagebox.askyesno(
            "⚠️ Daten unwiderruflich löschen?", 
            f"Möchtest du wirklich ALLE Werkstattaufträge und Sondereinträge für den Zeitraum\n\n--> {monat_name} {chosen_year} <--\n\nkomplett von der Festplatte löschen?"
        )
        
        if bestaetigung:
            vorher_auftraege = len(self.df)
            self.df = self.df[~((self.df["Datum"].apply(lambda d: d.year == chosen_year if isinstance(d, (date, datetime)) else False)) & 
                                (self.df["Datum"].apply(lambda d: d.month == chosen_month if isinstance(d, (date, datetime)) else False)))]
            geloeschte_auftraege = vorher_auftraege - len(self.df)
            
            vorher_sonder = len(self.df_sonder)
            self.df_sonder = self.df_sonder[~((self.df_sonder["Datum"].apply(lambda d: d.year == chosen_year if isinstance(d, (date, datetime)) else False)) & 
                                              (self.df_sonder["Datum"].apply(lambda d: d.month == chosen_month if isinstance(d, (date, datetime)) else False)))]
            geloeschte_sonder = vorher_sonder - len(self.df_sonder)
            
            self.df.to_csv(self.db_file, index=False)
            self.df_sonder.to_csv(self.sonder_file, index=False)
            
            messagebox.showinfo("Erfolg", f"Bereinigung abgeschlossen!\n\nEntfernte Aufträge: {geloeschte_auftraege}\nEntfernte Spezialtage: {geloeschte_sonder}")
            self.cleanup_window.destroy()
            self.setup_ui()

    def open_fz_management(self, modus):
        self.fz_window = tk.Toplevel(self.root)
        self.fz_window.title(f"Fahrzeugmanagement - Mode: {modus}")
        self.fz_window.geometry("950x650")
        self.fz_window.grab_set()
        
        self.current_mode = modus  
        self.fz_edit_idx = None
        self.setup_fz_ui()

    def setup_fz_ui(self):
        for w in self.fz_window.winfo_children(): w.destroy()
        
        zweck_ueberschrift = "Fahrbereich" if self.current_mode == "Sonnenschein" else "Aktueller Zweck"
        
        if self.current_mode == "Sonnenschein":
            current_df = self.df_sonnenschein
            title_color = "#007bff"
        else:
            current_df = self.df_privat
            title_color = "#6c757d"
            
        tk.Label(self.fz_window, text=f"Fahrzeugmanagement {self.current_mode}", font=("Arial", 14, "bold"), fg=title_color).pack(pady=10)
        
        table_frame = tk.Frame(self.fz_window); table_frame.pack(fill="both", expand=True, padx=15, pady=5)
        scrollbar = tk.Scrollbar(table_frame); scrollbar.pack(side=tk.RIGHT, fill="y")
        
        self.tree = ttk.Treeview(table_frame, columns=("kennzeichen", "hersteller", "modell", "zweck", "kunde"), show="headings", yscrollcommand=scrollbar.set)
        self.tree.pack(fill="both", expand=True)
        scrollbar.config(command=self.tree.yview)
        
        self.tree.heading("kennzeichen", text="Kennzeichen")
        self.tree.heading("hersteller", text="Hersteller")
        self.tree.heading("modell", text="Modell")
        self.tree.heading("zweck", text=zweck_ueberschrift)
        self.tree.heading("kunde", text="Zugeordneter Kunde")
        
        self.tree.column("kennzeichen", width=110, anchor="center")
        self.tree.column("hersteller", width=110, anchor="center")
        self.tree.column("modell", width=110, anchor="center")
        self.tree.column("zweck", width=180, anchor="w")
        self.tree.column("kunde", width=180, anchor="w")
        
        for idx, row in current_df.iterrows():
            kd_wert = row["Kunde"] if "Kunde" in row else ""
            self.tree.insert("", tk.END, iid=idx, values=(row["Kennzeichen"], row["Hersteller"], row["Modell"], row["Zweck"], kd_wert))
            
        btn_box = tk.Frame(self.fz_window); btn_box.pack(pady=5)
        tk.Button(btn_box, text="➕ Fahrzeug in neuen Auftrag übernehmen", bg="#17a2b8", fg="white", font=("Arial", 9, "bold"), command=self.uebernehme_fz_in_auftrag).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_box, text="✏ Ausgewähltes Fahrzeug bearbeiten", command=self.start_fz_edit).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_box, text="🗑 Fahrzeug löschen", bg="#dc3545", fg="white", command=self.delete_fz).pack(side=tk.LEFT, padx=5)

        self.fz_form = tk.LabelFrame(self.fz_window, text=f" Fahrzeug ({self.current_mode}) anlegen / bearbeiten ", font=("Arial", 10, "bold"))
        self.fz_form.pack(fill="x", padx=15, pady=10)
        f_grid = tk.Frame(self.fz_form); f_grid.pack(pady=5)
        
        def_vals = ["", "", "", "", ""]
        if self.fz_edit_idx is not None:
            r = current_df.loc[self.fz_edit_idx]
            def_vals = [
                str(r["Kennzeichen"]), 
                str(r["Hersteller"]), 
                str(r["Modell"]), 
                str(r["Zweck"]),
                str(r["Kunde"]) if "Kunde" in r and pd.notna(r["Kunde"]) else ""
            ]
            
        lbls = ["Kennzeichen:", "Hersteller:", "Modell:", "Zugeordneter Kunde:"]
        self.fz_entries = {}
        
        for i, text in enumerate(lbls[:3]):
            tk.Label(f_grid, text=text, font=("Arial", 9)).grid(row=i, column=0, sticky="e", pady=2, padx=5)
            e = tk.Entry(f_grid, width=40, font=("Arial", 9))
            e.insert(0, def_vals[i])
            e.grid(row=i, column=1, pady=2, columnspan=2, sticky="w")
            self.fz_entries[text] = e
            
        tk.Label(f_grid, text=f"{zweck_ueberschrift}:", font=("Arial", 9)).grid(row=3, column=0, sticky="e", pady=2, padx=5)
        
        if self.current_mode == "Sonnenschein":
            self.fahrbereich_liste = load_fahrbereiche()
            akt_wert = def_vals[3] if def_vals[3] in self.fahrbereich_liste else ("Ersatz" if "Ersatz" in self.fahrbereich_liste else self.fahrbereich_liste[0])
            
            self.fb_var = tk.StringVar(value=akt_wert)
            self.fb_dropdown = ttk.OptionMenu(f_grid, self.fb_var, akt_wert, *self.fahrbereich_liste)
            self.fb_dropdown.config(width=30)
            self.fb_dropdown.grid(row=3, column=1, pady=2, sticky="w")
            
            tk.Button(f_grid, text="➕ Neu", font=("Arial", 8, "bold"), bg="#17a2b8", fg="white", command=self.add_new_fahrbereich).grid(row=3, column=2, padx=5, pady=2, sticky="w")
        else:
            e_zweck = tk.Entry(f_grid, width=40, font=("Arial", 9))
            e_zweck.insert(0, def_vals[3])
            e_zweck.grid(row=3, column=1, pady=2, columnspan=2, sticky="w")
            self.fz_entries["Zweck:"] = e_zweck

        tk.Label(f_grid, text=lbls[3], font=("Arial", 9)).grid(row=4, column=0, sticky="e", pady=2, padx=5)
        e_kunde = tk.Entry(f_grid, width=40, font=("Arial", 9))
        e_kunde.insert(0, def_vals[4])
        e_kunde.grid(row=4, column=1, pady=2, columnspan=2, sticky="w")
        self.fz_entries["Kunde:"] = e_kunde

        save_btn_box = tk.Frame(self.fz_form); save_btn_box.pack(pady=5)
        fz_btn_txt = "Änderungen speichern" if self.fz_edit_idx is not None else "Neu anlegen"
        tk.Button(save_btn_box, text=fz_btn_txt, bg="#28a745", fg="white", font=("Arial", 9, "bold"), command=self.save_fz).pack(side=tk.LEFT, padx=5)
        if self.fz_edit_idx is not None:
            tk.Button(save_btn_box, text="Abbrechen", command=self.cancel_fz_edit).pack(side=tk.LEFT)

    def uebernehme_fz_in_auftrag(self):
        selected = self.tree.selection()
        if not selected: 
            messagebox.showwarning("Achtung", "Bitte wähle zuerst ein Fahrzeug aus der Liste aus!")
            return
            
        idx = int(selected[0])
        if self.current_mode == "Sonnenschein":
            row = self.df_sonnenschein.loc[idx]
        else:
            row = self.df_privat.loc[idx]
            
        self.vorausgefuellt_fz = {
            "Kunde": str(row["Kunde"]) if "Kunde" in row and pd.notna(row["Kunde"]) else "",
            "Kennzeichen": str(row["Kennzeichen"]),
            "Fahrzeug": f"{row['Hersteller']} {row['Modell']}".strip()
        }
        
        self.fz_window.destroy()
        self.update_detail_view()

    def add_new_fahrbereich(self):
        neuer_b = simpledialog.askstring("Neuer Fahrbereich", "Bitte gib den Namen des neuen Fahrbereichs ein:")
        if neuer_b:
            neuer_b = neuer_b.strip()
            if neuer_b:
                erfolgreich = save_fahrbereich(neuer_b)
                if erfolgreich:
                    self.setup_fz_ui()
                    self.fb_var.set(neuer_b)
                else:
                    messagebox.showinfo("Info", "Dieser Fahrbereich existiert bereits.")

    def start_fz_edit(self):
        selected = self.tree.selection()
        if not selected: messagebox.showwarning("Achtung", "Bitte Fahrzeug auswählen!"); return
        self.fz_edit_idx = int(selected[0])
        self.setup_fz_ui()
        
    def cancel_fz_edit(self):
        self.fz_edit_idx = None; self.setup_fz_ui()

    def save_fz(self):
        kz = self.fz_entries["Kennzeichen:"].get().strip()
        hs = self.fz_entries["Hersteller:"].get().strip()
        md = self.fz_entries["Modell:"].get().strip()
        kd = self.fz_entries["Kunde:"].get().strip()
        
        if self.current_mode == "Sonnenschein":
            zw = self.fb_var.get()
        else:
            zw = self.fz_entries["Zweck:"].get().strip()
        
        if not kz: messagebox.showwarning("Fehler", "Kennzeichen fehlt!"); return
        new_fz = {"Kennzeichen": kz, "Hersteller": hs, "Modell": md, "Zweck": zw, "Kunde": kd}
        
        if self.current_mode == "Sonnenschein":
            if self.fz_edit_idx is not None: self.df_sonnenschein.loc[self.fz_edit_idx] = new_fz
            else: self.df_sonnenschein = pd.concat([self.df_sonnenschein, pd.DataFrame([new_fz])], ignore_index=True)
            self.df_sonnenschein.to_csv(self.fz_sonnenschein_file, index=False)
        else:
            if self.fz_edit_idx is not None: self.df_privat.loc[self.fz_edit_idx] = new_fz
            else: self.df_privat = pd.concat([self.df_privat, pd.DataFrame([new_fz])], ignore_index=True)
            self.df_privat.to_csv(self.fz_privat_file, index=False)
            
        self.fz_edit_idx = None
        self.setup_fz_ui(); self.setup_ui()

    def delete_fz(self):
        selected = self.tree.selection()
        if not selected: messagebox.showwarning("Achtung", "Fahrzeug auswählen!"); return
        if messagebox.askyesno("Löschen", "Dieses Fahrzeug wirklich löschen?"):
            idx = int(selected[0])
            if self.current_mode == "Sonnenschein":
                self.df_sonnenschein = self.df_sonnenschein.drop(idx).reset_index(drop=True)
                self.df_sonnenschein.to_csv(self.fz_sonnenschein_file, index=False)
            else:
                self.df_privat = self.df_privat.drop(idx).reset_index(drop=True)
                self.df_privat.to_csv(self.fz_privat_file, index=False)
            self.setup_fz_ui(); self.setup_ui()


if __name__ == "__main__":
    root = tk.Tk()
    app = WerkstattApp(root)
    root.mainloop()