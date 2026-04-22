import os

def generate_docs():
    root = r"k:\gdrive_luisflorez\Mi unidad\PROYECTOS_LF\ProyectosE2\LBEn_EDIF_app\LBEn_APP_Resol016"
    ignore_folders = {".git", ".venv", "__pycache__", "dist", "build", ".gemini", ".mypy_cache", "scratch", ".ipynb_checkpoints"}
    ignore_files = {"arbolproyecto.md", "codigoproyecto.md", "CODIGO.md", "ARBOL.md"}

    # --- 1. Tree Generation ---
    tree = []
    tree.append("LBEn_APP_Resol016/")
    
    def walk_tree(current_path, prefix=""):
        items = sorted(os.listdir(current_path))
        items = [i for i in items if i not in ignore_folders and i not in ignore_files]
        
        for i, item in enumerate(items):
            is_last = (i == len(items) - 1)
            connector = "└── " if is_last else "├── "
            tree.append(f"{prefix}{connector}{item}")
            
            full_path = os.path.join(current_path, item)
            if os.path.isdir(full_path):
                new_prefix = prefix + ("    " if is_last else "│   ")
                walk_tree(full_path, new_prefix)

    walk_tree(root)
    tree_text = "\n".join(tree)
    
    arbol_header = "# Estructura del Proyecto: LBEn Resol 016/2024\n\n```text\n"
    arbol_footer = "\n```\n"
    
    with open(os.path.join(root, "arbolproyecto.md"), "w", encoding="utf-8") as f:
        f.write(arbol_header + tree_text + arbol_footer)

    # --- 2. Code Consolidation ---
    code_content = ["# Código Fuente Consolidado: LBEn Resol 016/2024\n"]
    
    def walk_code(current_path):
        items = sorted(os.listdir(current_path))
        items = [i for i in items if i not in ignore_folders]
        
        for item in items:
            full_path = os.path.join(current_path, item)
            if os.path.isdir(full_path):
                walk_code(full_path)
            else:
                if item.endswith(".py") or item == ".gitignore" or item == "requirements.txt":
                    rel_path = os.path.relpath(full_path, root)
                    if rel_path in ignore_files: continue
                    print(f"Adding {rel_path}...")
                    code_content.append(f"\n## Archivo: {rel_path}\n")
                    lang = "python" if item.endswith(".py") else "text"
                    code_content.append(f"```{lang}\n")
                    try:
                        with open(full_path, "r", encoding="utf-8") as f_in:
                            code_content.append(f_in.read())
                    except Exception as e:
                        code_content.append(f"Error reading file: {e}")
                    code_content.append("\n```\n")

    walk_code(root)
    
    with open(os.path.join(root, "codigoproyecto.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(code_content))

if __name__ == "__main__":
    generate_docs()
    print("Docs generated successfully.")
