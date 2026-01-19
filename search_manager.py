# search_manager.py
import re
import os

class SearchManager:
    def __init__(self):
        self.and_kws = []
        self.or_groups = [] 
        self.not_kws = []       # 普通词排除
        self.not_exts = []      # 【新增】精准后缀排除
        self.exact_exts = []    # 精准后缀包含

    def set_query(self, text):
        self.and_kws = []
        self.or_groups = []
        self.not_kws = []
        self.not_exts = []
        self.exact_exts = []
        
        if not text.strip(): return

        # 1. 处理排除逻辑 (以 ! 开头)
        # 匹配所有 ! 后面的词
        not_matches = re.findall(r'!(\S+)', text)
        for m in not_matches:
            low_m = m.lower()
            if low_m.startswith("."):
                # 如果是 !.doc 这种格式，加入精准后缀排除列表
                self.not_exts.append(low_m)
            else:
                self.not_kws.append(low_m)
        # 清除文本中的排除项
        text = re.sub(r'!\S+', '', text)

        # 2. 处理包含的精准后缀 (例如 .doc)
        ext_matches = re.findall(r'(?<!\S)\.\w+(?!\S)', text)
        for ext in ext_matches:
            self.exact_exts.append(ext.lower())
            text = text.replace(ext, "")

        # 3. 处理 OR (A | B)
        or_matches = re.findall(r'(\S+)\s*\|\s*(\S+)', text)
        for pair in or_matches:
            self.or_groups.append((pair[0].lower(), pair[1].lower()))
            text = text.replace(pair[0], "").replace(pair[1], "").replace("|", "")

        # 4. 处理 AND (普通词)
        self.and_kws = [w.lower() for w in text.split() if w]

    def is_match(self, name):
        name_lower = name.lower()
        # 获取真实后缀用于精准比对
        _, file_ext = os.path.splitext(name_lower)
        
        # --- A. 严格排除逻辑 ---
        # 如果是精准后缀排除 (!.doc)，必须全等才排除
        if self.not_exts and file_ext in self.not_exts:
            return False
        # 如果是普通词排除 (!word)，包含即排除
        if any(nk in name_lower for nk in self.not_kws):
            return False

        # --- B. 严格包含逻辑 ---
        if self.exact_exts and file_ext not in self.exact_exts:
            return False

        # --- C. 普通模糊匹配 ---
        if not all(ak in name_lower for ak in self.and_kws):
            return False
        
        for (a, b) in self.or_groups:
            if not (a in name_lower or b in name_lower):
                return False
            
        return True