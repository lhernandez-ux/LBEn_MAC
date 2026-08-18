"""
ui/pages/home.py
================
Pantalla de bienvenida — Hub principal de navegación.
"""

import customtkinter as ctk
from PIL import Image
import os
from ui.theme import COLORS, FONTS, DIMS
from ui.utils import resource_path


class HomePage(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color=COLORS.bg_main)
        self.app = master
        self._build()

    def _build(self):
        self.grid_columnconfigure(0, weight=0)  # sidebar
        self.grid_columnconfigure(1, weight=1)  # contenido
        self.grid_rowconfigure(0, weight=1)

        self._build_sidebar()
        self._build_contenido()

    # ── Sidebar ───────────────────────────────────────────────────────────────
    def _build_sidebar(self):
        sidebar = ctk.CTkFrame(
            self,
            fg_color=COLORS.bg_sidebar,
            width=DIMS.sidebar_width,
            corner_radius=0
        )
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)
        
        # Espaciador superior para centrar verticalmente
        ctk.CTkFrame(sidebar, fg_color="transparent", height=1).pack(expand=True)

        # Contenedor de contenido
        cnt = ctk.CTkFrame(sidebar, fg_color="transparent")
        cnt.pack(fill="x")

        # Título arriba del logo
        ctk.CTkLabel(
            cnt, text="Línea Base Energética\npara Edificios",
            font=(FONTS.family, FONTS.size_lg, "bold"),
            text_color=COLORS.text_white, justify="center"
        ).pack(pady=(0, 20))

        # Logo
        logo_path = resource_path(os.path.join("assets", "logo_lben.png"))
        if os.path.exists(logo_path):
            img = ctk.CTkImage(light_image=Image.open(logo_path),
                               dark_image=Image.open(logo_path),
                               size=(130, 130))
            ctk.CTkLabel(cnt, image=img, text="").pack(pady=(0, 20))
        else:
            ctk.CTkLabel(cnt, text="⚡", font=(FONTS.family, 42), text_color=COLORS.accent).pack(pady=(0, 20))

        # Resolución debajo del logo
        ctk.CTkLabel(
            cnt, text="Resolución UPME\n016 de 2024",
            font=(FONTS.family, FONTS.size_md, "bold"),
            text_color=COLORS.text_white, justify="center"
        ).pack(pady=(0, 24))

        # Separador
        ctk.CTkFrame(cnt, fg_color="#2D4F45", height=1, width=160).pack(pady=8)

        # Subtítulo
        ctk.CTkLabel(
            cnt, text="Modelos de referencia para\nmonitoreo del\nDesempeño Energético",
            font=(FONTS.family, FONTS.size_xs),
            text_color="#7A9B8E", justify="center", wraplength=180
        ).pack(pady=(16, 0))

        # Espaciador inferior para empujar la versión al fondo
        ctk.CTkFrame(sidebar, fg_color="transparent", height=1).pack(expand=True)

        # Botón de Licencia (arriba de la versión)
        ctk.CTkButton(
            sidebar,
            text="📜 Licencia",
            font=(FONTS.family, FONTS.size_xs),
            fg_color="transparent",
            text_color="#7A9B8E",
            hover_color=COLORS.bg_sidebar,
            corner_radius=DIMS.button_radius,
            height=24,
            command=self._mostrar_licencia
        ).pack(side="bottom", pady=(0, 4))

        # Versión
        ctk.CTkLabel(
            sidebar, text="v1.0.0",
            font=(FONTS.family, FONTS.size_xs),
            text_color="#4A6B5E"
        ).pack(side="bottom", pady=16)


    # ── Contenido principal ───────────────────────────────────────────────────
    def _build_contenido(self):
            contenido = ctk.CTkFrame(
                self, fg_color=COLORS.bg_main, corner_radius=0
            )
            contenido.grid(row=0, column=1, sticky="nsew")
            contenido.grid_columnconfigure(0, weight=1)
            contenido.grid_rowconfigure(4, weight=1)  # ← actualizado a 4

            # ── Header ────────────────────────────────────────────────────────────
            header = ctk.CTkFrame(
                contenido, fg_color=COLORS.bg_main, corner_radius=0
            )
            header.grid(row=0, column=0, sticky="ew", padx=48, pady=(20, 0))
            header.grid_columnconfigure(0, weight=1)

            top_row = ctk.CTkFrame(header, fg_color="transparent")
            top_row.pack(fill="x")

            ctk.CTkLabel(
                top_row,
                text="Bienvenido",
                font=(FONTS.family, FONTS.size_title, "bold"),
                text_color=COLORS.primary
            ).pack(side="left")

            ctk.CTkButton(
                top_row,
                text="📖 Guía de Usuario",
                font=(FONTS.family, FONTS.size_sm, "bold"),
                fg_color=COLORS.accent,
                text_color=COLORS.primary,
                hover_color="#D4E800",
                corner_radius=DIMS.button_radius,
                width=150,
                height=32,
                command=lambda: self.app.navegar("guia_usuario")
            ).pack(side="right")

            ctk.CTkLabel(
                header,
                text="Esta herramienta permite establecer la línea base y monitorear el desempeño energético en Edificios,\n"
                    "de acuerdo con la Resolución 016 de 2024.",
                font=(FONTS.family, FONTS.size_md),
                text_color=COLORS.text_secondary,
                justify="left"
            ).pack(anchor="w", pady=(6, 0))

            # ── Rutas principales ─────────────────────────────────────────────────
            rutas = ctk.CTkFrame(
                contenido, fg_color=COLORS.bg_main, corner_radius=0
            )
            rutas.grid(row=1, column=0, sticky="ew", padx=48, pady=(28, 0))  # ← row=1
            rutas.grid_columnconfigure((0, 1), weight=1)

            self._ruta_card(
                rutas,
                icono="🔍",
                titulo="Análisis Exploratorio",
                descripcion="No sé qué modelo usar.\nIdentificar variables y recibir\nrecomendación del sistema.",
                boton_texto="Empezar",
                boton_cmd=lambda: self.app.navegar("exploratorio_config"),
                destacado=True,
                col=0
            )

            self._ruta_card(
                rutas,
                icono="📋",
                titulo="Modelado Directo",
                descripcion="Ya sé qué modelo usar.\nIr directo a la configuración\nde un modelo específico.",
                boton_texto="Empezar",
                boton_cmd=lambda: self.app.navegar("seleccion_modelo"),
                destacado=False,
                col=1
            )

            # ── Cards de features ─────────────────────────────────────────────────
            features_wrapper = ctk.CTkFrame(
                contenido, fg_color=COLORS.bg_main, corner_radius=0
            )
            features_wrapper.grid(row=2, column=0, sticky="ew", padx=48, pady=(28, 0))  # ← row=2

        # Título centrado con líneas y barras de color
            title_row = ctk.CTkFrame(features_wrapper, fg_color="transparent")
            title_row.pack(fill="x", pady=(0, 12))
            title_row.grid_columnconfigure(1, weight=0)
            title_row.grid_columnconfigure(0, weight=1)
            title_row.grid_columnconfigure(2, weight=1)

            ctk.CTkFrame(title_row, fg_color=COLORS.border, height=1).grid(
                row=0, column=0, sticky="ew", padx=(0, 10)
            )

            center = ctk.CTkFrame(title_row, fg_color="transparent")
            center.grid(row=0, column=1)

            ctk.CTkFrame(center, fg_color=COLORS.accent, width=3, height=18, corner_radius=2).pack(
                side="left", padx=(0, 8)
            )
            ctk.CTkLabel(
                center,
                text="¿Qué incluye la herramienta?",
                font=(FONTS.family, FONTS.size_lg, "bold"),
                text_color=COLORS.text_secondary
            ).pack(side="left")
            ctk.CTkFrame(center, fg_color=COLORS.accent, width=3, height=18, corner_radius=2).pack(
                side="left", padx=(8, 0)
            )

            ctk.CTkFrame(title_row, fg_color=COLORS.border, height=1).grid(
                row=0, column=2, sticky="ew", padx=(10, 0)
            )

            features = ctk.CTkFrame(features_wrapper, fg_color=COLORS.bg_main, corner_radius=0)
            features.pack(fill="x")

            self._feature_card(features, "📊", "3 Modelos",
                            "Absoluto · Cociente · Métodos Estadísticos", 0)
            self._feature_card(features, "📥", "Hojas de Cálculo",
                            "Descarga y Edita tus Datos", 1)
            self._feature_card(features, "📈", "Gráficos",
                            "Línea base · Desempeño Acum.", 2)

            # ── Botón abrir proyecto ──────────────────────────────────────────────
            footer = ctk.CTkFrame(
                contenido, fg_color=COLORS.bg_main, corner_radius=0
            )
            footer.grid(row=3, column=0, sticky="sew", padx=48, pady=(20, 32))  # ← row=3
            footer.grid_columnconfigure(0, weight=1)

            ctk.CTkButton(
                footer,
                text="📄  Informe UPME Resolución 016 de 2024",
                font=(FONTS.family, FONTS.size_md),
                fg_color=COLORS.bg_card,
                text_color=COLORS.primary,
                hover_color=COLORS.border,
                border_width=1,
                border_color=COLORS.border,
                corner_radius=DIMS.button_radius,
                height=44,
                command=lambda: self.app.navegar("informe_upme")
            ).grid(row=0, column=0, sticky="ew")

            ctk.CTkLabel(
                footer,
                text="© 2026 — Herramienta de análisis energético  |  Resolución UPME 016/2024",
                font=(FONTS.family, FONTS.size_xs),
                text_color=COLORS.text_secondary
            ).grid(row=1, column=0, pady=(8, 0))

            # ── Botón RESET (Flotante) ────────────────────────────────────────────
            ctk.CTkButton(
                contenido,
                text="🔄 RESET",
                font=(FONTS.family, FONTS.size_sm, "bold"),
                fg_color=COLORS.accent,
                text_color=COLORS.primary,
                hover_color="#D4E800",
                corner_radius=DIMS.button_radius,
                width=100,
                height=32,
                command=self.app.reiniciar_app
            ).place(relx=0.97, rely=0.97, anchor="se")
    # ── Helpers ───────────────────────────────────────────────────────────────
    def _mostrar_licencia(self):
        # Evita duplicar la ventana si ya está abierta
        if hasattr(self, "_licencia_win") and self._licencia_win is not None and self._licencia_win.winfo_exists():
            self._licencia_win.focus()
            self._licencia_win.lift()
            return

        win = ctk.CTkToplevel(self)
        self._licencia_win = win
        win.title("Licencia de Uso")
        win.geometry("620x520")
        win.minsize(480, 360)
        win.configure(fg_color=COLORS.bg_main)

        # Hace la ventana modal (bloquea la principal mientras está abierta)
        win.transient(self.app)
        win.grab_set()

        # Centrar respecto a la ventana principal
        win.update_idletasks()
        x = self.app.winfo_x() + (self.app.winfo_width() - 620) // 2
        y = self.app.winfo_y() + (self.app.winfo_height() - 520) // 2
        win.geometry(f"+{x}+{y}")

        # Header
        header = ctk.CTkFrame(win, fg_color=COLORS.primary, corner_radius=0, height=56)
        header.pack(fill="x")
        header.pack_propagate(False)
        ctk.CTkLabel(
            header, text="📜  Licencia de Uso del Software",
            font=(FONTS.family, FONTS.size_lg, "bold"),
            text_color=COLORS.text_white
        ).pack(side="left", padx=20)

        # Cuerpo con scroll
        body = ctk.CTkTextbox(
            win,
            fg_color=COLORS.bg_card,
            text_color=COLORS.text_secondary,
            font=(FONTS.family, FONTS.size_sm),
            wrap="word",
            corner_radius=DIMS.card_radius
        )
        body.pack(fill="both", expand=True, padx=20, pady=(16, 12))
        body.insert("1.0", self._texto_licencia())
        body.configure(state="disabled")  # solo lectura

        # Footer con botón cerrar
        footer = ctk.CTkFrame(win, fg_color=COLORS.bg_main, corner_radius=0)
        footer.pack(fill="x", padx=20, pady=(0, 16))
        ctk.CTkButton(
            footer,
            text="Cerrar",
            font=(FONTS.family, FONTS.size_sm, "bold"),
            fg_color=COLORS.accent,
            text_color=COLORS.primary,
            hover_color="#D4E800",
            corner_radius=DIMS.button_radius,
            height=36,
            width=120,
            command=win.destroy
        ).pack(side="right")

        win.protocol("WM_DELETE_WINDOW", win.destroy)

    def _texto_licencia(self):
        path = resource_path(os.path.join("assets", "licencia.txt"))
        try:
            with open(path, "r", encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            return (
                "No se encontró el archivo de licencia.\n"
                f"Ruta esperada: {path}"
            )
        except Exception as e:
            return f"Error al cargar la licencia:\n{e}"
      
    def _feature_card(self, parent, icono, titulo, subtitulo, col):
        card = ctk.CTkFrame(
            parent,
            fg_color=COLORS.bg_card,
            corner_radius=DIMS.card_radius,
            border_width=1,
            border_color=COLORS.border
        )
        card.grid(row=0, column=col, padx=(0, 12) if col < 2 else 0,
                  sticky="ew")
        parent.grid_columnconfigure(col, weight=1)

        ctk.CTkLabel(
            card, text=icono,
            font=(FONTS.family, 24)
        ).pack(pady=(16, 4))

        ctk.CTkLabel(
            card, text=titulo,
            font=(FONTS.family, FONTS.size_sm, "bold"),
            text_color=COLORS.primary
        ).pack()

        ctk.CTkLabel(
            card, text=subtitulo,
            font=(FONTS.family, FONTS.size_xs),
            text_color=COLORS.text_secondary
        ).pack(pady=(2, 16))

    def _ruta_card(self, parent, icono, titulo, descripcion,
                   boton_texto, boton_cmd, destacado, col):
        fg = COLORS.primary if destacado else COLORS.bg_card
        txt = COLORS.text_white if destacado else COLORS.primary
        txt2 = "#A8C4BC" if destacado else COLORS.text_secondary
        btn_fg = COLORS.accent if destacado else COLORS.primary
        btn_txt = COLORS.primary if destacado else COLORS.text_white

        card = ctk.CTkFrame(
            parent,
            fg_color=fg,
            corner_radius=DIMS.card_radius,
            border_width=1,
            border_color=COLORS.border
        )
        card.grid(row=0, column=col,
                  padx=(0, 12) if col == 0 else 0,
                  sticky="nsew", pady=4)

        ctk.CTkLabel(
            card, text=icono,
            font=(FONTS.family, 28),
        ).pack(pady=(20, 6))

        ctk.CTkLabel(
            card, text=titulo,
            font=(FONTS.family, FONTS.size_lg, "bold"),
            text_color=txt
        ).pack()

        ctk.CTkLabel(
            card, text=descripcion,
            font=(FONTS.family, FONTS.size_sm),
            text_color=txt2,
            justify="center"
        ).pack(pady=(8, 16), padx=16)

        ctk.CTkButton(
            card,
            text=boton_texto,
            font=(FONTS.family, FONTS.size_sm, "bold"),
            fg_color=btn_fg,
            text_color=btn_txt,
            hover_color=COLORS.accent if not destacado else "#D4E800",
            corner_radius=DIMS.button_radius,
            height=38,
            command=boton_cmd
        ).pack(pady=(0, 20), padx=24, fill="x")