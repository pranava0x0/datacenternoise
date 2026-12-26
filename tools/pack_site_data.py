"""Losslessly compact noise scripts while retaining synchronous and file:// loading.

Store object field names once per shape, share repeated values, delta-encode scaled
numeric arrays into base64 varints, and RLE/2D-delta-encode ASCII contour grids.
The decoder creates independent objects, so the viewer can mutate decoded grids.
"""
import base64
from collections import Counter
import json
import math


PREFIX = "window.NOISE = "
MIN_SHARED_SIZE = 40
MAX_SAFE_DELTA = 2_000_000_000_000_000


def compact(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=True)


def _pack_numbers(values):
    """Encode an exact scaled-integer numeric list as [-3, scale, base64(zigzag_leb128_deltas)]."""
    if len(values) < 4:
        return None
    for x in values:
        if (type(x) not in (int, float) or abs(x) > MAX_SAFE_DELTA or not math.isfinite(x)
                or (x == 0 and math.copysign(1.0, x) < 0)):
            return None
    for scale in (1, 10, 100, 1000):
        deltas = []
        prev = 0
        ok = True
        for x in values:
            n = x if (scale == 1 and type(x) is int) else round(x * scale)
            if abs(n) > MAX_SAFE_DELTA or (n if scale == 1 else n / scale) != x:
                ok = False
                break
            d = n - prev
            if abs(d) > MAX_SAFE_DELTA:
                ok = False
                break
            deltas.append(d)
            prev = n
        if ok:
            buf = bytearray()
            for d in deltas:
                z = (-d * 2 - 1) if d < 0 else (d * 2)
                while z >= 0x80:
                    buf.append((z & 0x7F) | 0x80)
                    z >>= 7
                buf.append(z)
            return [-3, scale, base64.b64encode(buf).decode("ascii")]
    return None


def _pack_ascii_grid(text, stride_hint=0):
    """Encode a 7-bit ASCII string via row/char-delta + RLE into [-4, stride, b0, base64]."""
    if len(text) < 32 or not text.isascii():
        return None
    raw = text.encode("ascii")
    stride = stride_hint if (1 < stride_hint < len(raw) and len(raw) % stride_hint == 0) else 1
    deltas = [raw[i] - (raw[i - stride] if i >= stride else raw[i - 1]) for i in range(1, len(raw))]
    buf = bytearray()
    i, n = 0, len(deltas)
    while i < n:
        d = deltas[i]
        if d == 0:
            run = 1
            while i + run < n and deltas[i + run] == 0 and run < 128:
                run += 1
            buf.append(run - 1)
            i += run
        elif d == 1 or d == -1:
            run = 1
            while i + run < n and deltas[i + run] == d and run < 32:
                run += 1
            buf.append((0x80 if d == 1 else 0xA0) | (run - 1))
            i += run
        elif -31 <= d <= 31:
            buf.append(d + 223)
            i += 1
        else:
            buf.append(0xFF)
            buf.append(d + 128)
            i += 1
    return [-4, stride, raw[0], base64.b64encode(buf).decode("ascii")]


def pack_noise_script(script):
    """Pack only plain NOISE assignments; leave other or already packed JS alone."""
    if not script.startswith(PREFIX):
        return script
    data = json.loads(script[len(PREFIX):].strip().removesuffix(";"))
    stride_hint = (data.get("grid", {}).get("nx", 0)
                   if isinstance(data, dict) and isinstance(data.get("grid"), dict) else 0)
    if not isinstance(stride_hint, int) or isinstance(stride_hint, bool):
        stride_hint = 0
    counts = Counter()
    node_keys = {}

    def count(value):
        if isinstance(value, dict):
            parts = []
            for k, child in value.items():
                parts.append(compact(k) + ":" + count(child))
            key = "{" + ",".join(parts) + "}"
            node_keys[id(value)] = key
            if len(key) >= MIN_SHARED_SIZE:
                counts[key] += 1
            return key
        if isinstance(value, list):
            key = "[" + ",".join(count(child) for child in value) + "]"
            node_keys[id(value)] = key
            if len(key) >= MIN_SHARED_SIZE:
                counts[key] += 1
            return key
        key = compact(value)
        if isinstance(value, str) and len(key) >= MIN_SHARED_SIZE:
            counts[key] += 1
        return key

    count(data)
    shapes, shared = [], []
    shape_ids, shared_ids = {}, {}

    def pack(value):
        if isinstance(value, (dict, list)):
            key = node_keys[id(value)]
        elif isinstance(value, str):
            key = compact(value)
        else:
            key = None
        if key in shared_ids:
            return [-2, shared_ids[key]]
        if isinstance(value, dict):
            shape = tuple(value)
            if shape not in shape_ids:
                shape_ids[shape] = len(shapes)
                shapes.append(shape)
            result = [shape_ids[shape]] + [pack(child) for child in value.values()]
        elif isinstance(value, list):
            fallback = [-1] + [pack(child) for child in value]
            num_packed = _pack_numbers(value)
            result = (num_packed if num_packed is not None
                      and len(compact(num_packed)) < len(compact(fallback)) else fallback)
        elif isinstance(value, str):
            grid_packed = _pack_ascii_grid(value, stride_hint)
            result = (grid_packed if grid_packed is not None
                      and len(compact(grid_packed)) < len(key) else value)
        else:
            result = value
        n_uses = counts.get(key, 0)
        if n_uses > 1:
            enc_len = len(compact(result))
            ref_len = len(compact([-2, len(shared)]))
            if n_uses * enc_len > enc_len + 1 + n_uses * (ref_len + 1):
                index = len(shared)
                shared_ids[key] = index
                shared.append(result)
                return [-2, index]
        return result

    body = pack(data)
    packed = '''// Lossless shared fields and binary-packed grids/arrays. Generated by tools/pack_site_data.py.
window.NOISE = (([shapes, shared, body]) => {
  let lut;
  function bytes(s) {
    if (typeof Buffer === "function") return Buffer.from(s, "base64");
    if (typeof atob === "function") {
      const bin = atob(s), out = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
      return out;
    }
    if (!lut) {
      lut = new Uint8Array(128);
      for (let i = 0; i < 64; i++) lut["ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/".charCodeAt(i)] = i;
    }
    const n = s.length, pad = s[n - 1] === "=" ? (s[n - 2] === "=" ? 2 : 1) : 0;
    const out = new Uint8Array((n / 4) * 3 - pad);
    for (let i = 0, j = 0; i < n; i += 4) {
      const v = (lut[s.charCodeAt(i)] << 18) | (lut[s.charCodeAt(i + 1)] << 12) |
                (lut[s.charCodeAt(i + 2)] << 6) | lut[s.charCodeAt(i + 3)];
      out[j++] = v >> 16;
      if (j < out.length) out[j++] = (v >> 8) & 255;
      if (j < out.length) out[j++] = v & 255;
    }
    return out;
  }
  function unpack(value) {
    if (!Array.isArray(value)) return value;
    if (value[0] === -1) return value.slice(1).map(unpack);
    if (value[0] === -2) return unpack(shared[value[1]]);
    if (value[0] === -3) {
      const scale = value[1], buf = bytes(value[2]), out = [];
      for (let i = 0, prev = 0; i < buf.length;) {
        let z = 0, m = 1, b;
        do { b = buf[i++]; z += (b & 127) * m; m *= 128; } while (b & 128);
        prev += z % 2 ? -((z + 1) / 2) : z / 2;
        out.push(scale === 1 ? prev : prev / scale);
      }
      return out;
    }
    if (value[0] === -4) {
      const [, stride, b0, b64] = value, buf = bytes(b64), out = [b0];
      for (let i = 0; i < buf.length;) {
        const op = buf[i++];
        if (op < 128) for (let r = op + 1; r--;) out.push(out[out.length >= stride ? out.length - stride : out.length - 1]);
        else if (op < 192) {
          const step = op < 160 ? 1 : -1;
          for (let r = (op & 31) + 1; r--;) out.push(out[out.length >= stride ? out.length - stride : out.length - 1] + step);
        } else {
          const d = op < 255 ? op - 223 : buf[i++] - 128;
          out.push(out[out.length >= stride ? out.length - stride : out.length - 1] + d);
        }
      }
      let s = "";
      for (let i = 0; i < out.length; i += 8192) s += String.fromCharCode(...out.slice(i, i + 8192));
      return s;
    }
    return Object.fromEntries(shapes[value[0]].map((key, i) => [key, unpack(value[i + 1])]));
  }
  return unpack(body);
})(''' + compact([shapes, shared, body]) + ');\n'
    return packed if len(packed.encode("utf-8")) < len(script.encode("utf-8")) else script
