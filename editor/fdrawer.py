"""
Font Drawer for the Editor simulator (NON-bitpacked framebuffer).
We keep the same font file format as the engine, but draw via fb.pixel()
so it works with SimulatedScreen + ScreenFrameBufferAdapter.
"""

__version__ = "0.1.3-editor-text-fixed"


class FontLoaderError(Exception):
    pass


class FontLoader:
    def __init__(self, font_name):
        # Try multiple locations for font files
        possible_paths = [
            f"{font_name}.bin",                     # working dir
            f"editor/{font_name}.bin",              # editor local fonts
            f"MiniEngine/fonts/{font_name}.bin",    # engine fonts
            f"../MiniEngine/fonts/{font_name}.bin", # relative path (if run from editor/)
            f"../{font_name}.bin",                  # project root
        ]

        font_path = None
        for p in possible_paths:
            try:
                with open(p, "rb"):
                    font_path = p
                    break
            except OSError:
                pass

        if font_path is None:
            raise Exception(
                f"Missing {font_name}.bin file — searched:\n"
                + "\n".join(" - " + p for p in possible_paths)
            )

        with open(font_path, "rb") as f:
            header = f.read(4)
            if header != bytes((0x21, 0x46, 0x44, 0x01)):
                raise Exception("Invalid Magic Key!")

            self.width    = f.read(1)[0]
            self.height   = f.read(1)[0]
            self.datasize = f.read(1)[0]
            self.entries  = f.read(1)[0]
            self.data = bytearray(f.read())
            self.mv   = memoryview(self.data)

        self._index = {}
        self._build_index()
        self.descender = self.get_descender()

    def get_width(self, word):
        return len(word) * self.width

    def _build_index(self):
        cursor   = 0
        data_len = len(self.data)
        mv       = self.mv
        datasize = self.datasize

        while cursor + 2 <= data_len:
            ch   = mv[cursor]
            size = mv[cursor + 1]
            self._index[ch] = (cursor + 2, size)
            cursor += 2 + (size * datasize)

    def _extract_char_data(self, cursor, count):
        r        = []
        mv       = self.mv
        datasize = self.datasize
        for _ in range(count):
            v = 0
            for _b in range(datasize):
                v = (v << 8) | mv[cursor]
                cursor += 1
            r.append(v)
        return r

    def get_descender(self):
        _max_height = 0
        cursor      = 0
        data_len    = len(self.data)
        mv          = self.mv
        datasize    = self.datasize

        while cursor + 2 <= data_len:
            size         = mv[cursor + 1]
            cursor_data  = cursor + 2
            values       = self._extract_char_data(cursor_data, size)
            for val in values:
                bits = val.bit_length()
                if bits > _max_height:
                    _max_height = bits
            cursor += 2 + (size * datasize)

        return max(0, _max_height - self.height)

    def __getitem__(self, char_code):
        assert 0 <= char_code <= 255
        info = self._index.get(char_code)
        if info is None:
            raise KeyError(f"Missing char_code {char_code} in font data")
        cursor, size = info
        return self._extract_char_data(cursor, size)


class FontDrawer:
    def __init__(self, frame_buffer, font_name):
        # frame_buffer is ScreenFrameBufferAdapter in the editor
        self.fb = frame_buffer
        self.font_name  = font_name
        self._font      = FontLoader(font_name)
        self._fontscale = 4
        self._fontcolor = 1
        self._bgcolor   = 0

        # Width of space = width of 'I' if present
        idx = self._font._index.get(73, None)
        self._space = idx[1] if idx is not None else self._font.width

        self._spacing   = 2
        self._fb_width  = getattr(self.fb, "width", 128)
        self._fb_height = getattr(self.fb, "height", 64)

    # ------------- properties -------------

    @property
    def font(self):
        return self._font

    @property
    def color(self):
        return self._fontcolor

    @color.setter
    def color(self, value):
        self._fontcolor = 1 if value else 0

    @property
    def bgcolor(self):
        return self._bgcolor

    @bgcolor.setter
    def bgcolor(self, value):
        self._bgcolor = 1 if value else 0

    @property
    def spacing(self):
        return self._spacing

    @spacing.setter
    def spacing(self, value):
        assert 0 <= value <= 10
        self._spacing = value

    @property
    def scale(self):
        return self._fontscale

    @scale.setter
    def scale(self, value):
        assert 1 <= value <= 4
        self._fontscale = value

    # ------------- drawing -------------

    def print_char(self, char, x, y):
        """
        Draw a single character using fb.pixel(), so it works with the editor
        simulator (non bit-packed framebuffer).
        """
        fb = self.fb
        font = self._font
        scale = self._fontscale
        fg = self._fontcolor
        bg = self._bgcolor

        # Normalize char → index
        if isinstance(char, str):
            assert len(char) == 1
            index = ord(char)
        elif isinstance(char, int):
            index = char
        else:
            raise TypeError("char must be str or int")

        # Space shortcut
        if index == 32:
            w = self._space * scale
            return w, w

        # If completely off-screen horizontally, still return width
        info = font._index.get(index)
        if info is None:
            # placeholder block
            fixed_w = font.width * scale
            for xx in range(fixed_w):
                for yy in range(font.height * scale):
                    fb.pixel(x + xx, y + yy, fg)
            return fixed_w, fixed_w

        cursor, columns = info
        char_width = columns * scale

        # Off-right quick check
        if x >= self._fb_width or y >= self._fb_height:
            return char_width, font.width * scale

        datasize = font.datasize
        height   = font.height

        # For each column in the glyph
        for col in range(columns):
            # Rebuild bits for this column
            bits = 0
            base = cursor + col * datasize
            for b in range(datasize):
                bits = (bits << 8) | font.data[base + b]

            col_x = x + col * scale

            # For each row in the glyph
            for row in range(height):
                bit_on = (bits >> row) & 1

                # Foreground
                if bit_on and fg:
                    for sy in range(scale):
                        py = y + row * scale + sy
                        if not (0 <= py < self._fb_height):
                            continue
                        for sx in range(scale):
                            px = col_x + sx
                            if 0 <= px < self._fb_width:
                                fb.pixel(px, py, 1)

                # Optional solid background
                elif (not bit_on) and bg:
                    for sy in range(scale):
                        py = y + row * scale + sy
                        if not (0 <= py < self._fb_height):
                            continue
                        for sx in range(scale):
                            px = col_x + sx
                            if 0 <= px < self._fb_width:
                                fb.pixel(px, py, 0)

        return char_width, font.width * scale

    def print_str(self, text, x, y):
        xpos    = x
        scale   = self._fontscale
        spacing = self._spacing * scale
        pc      = self.print_char

        for ch in text:
            w, _ = pc(ch, xpos, y)
            xpos += w + spacing
