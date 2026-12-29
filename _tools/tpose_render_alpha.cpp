#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>

struct Vec3 {
    float x, y, z;
};

static inline Vec3 norm(Vec3 a) {
    float l = std::sqrt(a.x * a.x + a.y * a.y + a.z * a.z);
    return l > 1e-8f ? Vec3{a.x / l, a.y / l, a.z / l} : Vec3{0, 1, 0};
}
static inline float dot(Vec3 a, Vec3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static inline float edge(float ax, float ay, float bx, float by, float cx, float cy) {
    return (cx - ax) * (by - ay) - (cy - ay) * (bx - ax);
}

static inline void sample_bilinear(
    const uint8_t* tex, uint32_t tw, uint32_t th, float u, float v,
    float& r, float& g, float& b, float& a
) {
    if (tw == 0 || th == 0) { r = g = b = 200.f; a = 255.f; return; }
    u = u - std::floor(u);
    v = v - std::floor(v);
    float fx = u * (float)(tw - 1);
    float fy = v * (float)(th - 1);
    int x0 = (int)std::floor(fx);
    int y0 = (int)std::floor(fy);
    int x1 = std::min((int)tw - 1, x0 + 1);
    int y1 = std::min((int)th - 1, y0 + 1);
    float tx = fx - x0;
    float ty = fy - y0;

    auto fetch = [&](int x, int y, int c) -> float {
        return (float)tex[((uint32_t)y * tw + (uint32_t)x) * 4 + c];
    };
    auto bilerp = [&](int c) -> float {
        float c00 = fetch(x0, y0, c), c10 = fetch(x1, y0, c);
        float c01 = fetch(x0, y1, c), c11 = fetch(x1, y1, c);
        float top = c00 + (c10 - c00) * tx;
        float bot = c01 + (c11 - c01) * tx;
        return top + (bot - top) * ty;
    };
    r = bilerp(0); g = bilerp(1); b = bilerp(2); a = bilerp(3);
}

// Input binary format (little-endian):
//   uint32 vcount
//   float pos[vcount*3], uv[vcount*2], nrm[vcount*3]
//   uint32 icount
//   uint32 idx[icount]
//   uint8  tslot[icount/3]   (0=tex0, 1=tex1, 2=translucent mannequin)
//   uint32 tw0, th0, uint8 tex0[tw0*th0*4]
//   uint32 tw1, th1, uint8 tex1[tw1*th1*4]
//   uint32 ow, oh
//   float  yaw_deg, pitch_deg
//   float  mr, mg, mb, malpha   (mannequin tint RGB 0..255 and opacity 0..1)
int main() {
    uint32_t vcount = 0, icount = 0;
    uint32_t tw0 = 0, th0 = 0, tw1 = 0, th1 = 0;
    uint32_t ow = 0, oh = 0;
    float yaw_deg = 24.0f, pitch_deg = 8.0f;
    float mr = 154.0f, mg = 160.0f, mb = 166.0f, malpha = 0.45f;

    if (std::fread(&vcount, 4, 1, stdin) != 1) return 1;
    std::vector<float> pos(vcount * 3), uv(vcount * 2), nrm(vcount * 3);
    if (vcount > 0) {
        if (std::fread(pos.data(), 4, vcount * 3, stdin) != vcount * 3) return 1;
        if (std::fread(uv.data(), 4, vcount * 2, stdin) != vcount * 2) return 1;
        if (std::fread(nrm.data(), 4, vcount * 3, stdin) != vcount * 3) return 1;
    }
    if (std::fread(&icount, 4, 1, stdin) != 1) return 1;
    std::vector<uint32_t> idx(icount);
    std::vector<uint8_t> tslot(icount / 3);
    if (icount > 0) {
        if (std::fread(idx.data(), 4, icount, stdin) != icount) return 1;
        if (std::fread(tslot.data(), 1, icount / 3, stdin) != icount / 3) return 1;
    }

    if (std::fread(&tw0, 4, 1, stdin) != 1) return 1;
    if (std::fread(&th0, 4, 1, stdin) != 1) return 1;
    std::vector<uint8_t> tex0(tw0 * th0 * 4);
    if (tw0 * th0 > 0 && std::fread(tex0.data(), 1, tw0 * th0 * 4, stdin) != tw0 * th0 * 4) return 1;

    if (std::fread(&tw1, 4, 1, stdin) != 1) return 1;
    if (std::fread(&th1, 4, 1, stdin) != 1) return 1;
    std::vector<uint8_t> tex1(tw1 * th1 * 4);
    if (tw1 * th1 > 0 && std::fread(tex1.data(), 1, tw1 * th1 * 4, stdin) != tw1 * th1 * 4) return 1;

    if (std::fread(&ow, 4, 1, stdin) != 1) return 1;
    if (std::fread(&oh, 4, 1, stdin) != 1) return 1;
    if (std::fread(&yaw_deg, 4, 1, stdin) != 1) return 1;
    if (std::fread(&pitch_deg, 4, 1, stdin) != 1) return 1;
    if (std::fread(&mr, 4, 1, stdin) != 1) return 1;
    if (std::fread(&mg, 4, 1, stdin) != 1) return 1;
    if (std::fread(&mb, 4, 1, stdin) != 1) return 1;
    if (std::fread(&malpha, 4, 1, stdin) != 1) return 1;

    float minx = 1e9f, miny = 1e9f, minz = 1e9f;
    float maxx = -1e9f, maxy = -1e9f, maxz = -1e9f;
    for (uint32_t i : idx) {
        if (i >= vcount) continue;
        float x = pos[i * 3], y = pos[i * 3 + 1], z = pos[i * 3 + 2];
        minx = std::min(minx, x); maxx = std::max(maxx, x);
        miny = std::min(miny, y); maxy = std::max(maxy, y);
        minz = std::min(minz, z); maxz = std::max(maxz, z);
    }
    if (minx > maxx) { minx = miny = minz = -1.f; maxx = maxy = maxz = 1.f; }
    float cx = 0.5f * (minx + maxx);
    float cy = 0.5f * (miny + maxy);
    float cz = 0.5f * (minz + maxz);

    float yaw = yaw_deg * 3.14159265f / 180.0f;
    float pitch = pitch_deg * 3.14159265f / 180.0f;
    float cyw = std::cos(yaw), syw = std::sin(yaw);
    float cpt = std::cos(pitch), spt = std::sin(pitch);

    std::vector<Vec3> cpos(vcount), cnrm(vcount);
    float rminx = 1e9f, rminy = 1e9f, rmaxx = -1e9f, rmaxy = -1e9f;
    for (uint32_t i = 0; i < vcount; ++i) {
        float x = pos[i * 3] - cx;
        float y = pos[i * 3 + 1] - cy;
        float z = pos[i * 3 + 2] - cz;
        float x1 = x * cyw + z * syw;
        float z1 = -x * syw + z * cyw;
        float y2 = y * cpt - z1 * spt;
        float z2 = y * spt + z1 * cpt;
        cpos[i] = {x1, y2, z2};

        float nx = nrm[i * 3], ny = nrm[i * 3 + 1], nz = nrm[i * 3 + 2];
        float nx1 = nx * cyw + nz * syw;
        float nz1 = -nx * syw + nz * cyw;
        float ny2 = ny * cpt - nz1 * spt;
        float nz2 = ny * spt + nz1 * cpt;
        cnrm[i] = norm({nx1, ny2, nz2});
    }
    for (uint32_t i : idx) {
        if (i >= vcount) continue;
        rminx = std::min(rminx, cpos[i].x); rmaxx = std::max(rmaxx, cpos[i].x);
        rminy = std::min(rminy, cpos[i].y); rmaxy = std::max(rmaxy, cpos[i].y);
    }
    float span = std::max(rmaxx - rminx, rmaxy - rminy);
    if (span < 1e-5f) span = 1.0f;
    float scale = 0.86f * std::min(ow, oh) / span;
    float rcx = 0.5f * (rminx + rmaxx);
    float rcy = 0.5f * (rminy + rmaxy);

    uint32_t npix = ow * oh;
    std::vector<uint8_t> out(npix * 4);
    std::vector<float> z_opaque(npix, -1e9f);
    std::vector<float> z_mannequin(npix, -1e9f);
    std::vector<float> m_lum(npix, 0.0f);

    for (uint32_t y = 0; y < oh; ++y) {
        float t = (float)y / (float)std::max(1u, oh - 1);
        uint8_t br = (uint8_t)(28 + t * 16);
        uint8_t bg = (uint8_t)(32 + t * 18);
        uint8_t bb = (uint8_t)(40 + t * 22);
        for (uint32_t x = 0; x < ow; ++x) {
            uint32_t p = (y * ow + x) * 4;
            out[p] = br; out[p + 1] = bg; out[p + 2] = bb; out[p + 3] = 255;
        }
    }

    Vec3 light1 = norm({0.35f, 0.65f, 0.90f});
    Vec3 light2 = norm({-0.55f, 0.25f, 0.55f});

    for (size_t t = 0; t + 2 < icount; t += 3) {
        uint32_t i0 = idx[t], i1 = idx[t + 1], i2 = idx[t + 2];
        if (i0 >= vcount || i1 >= vcount || i2 >= vcount) continue;
        uint8_t slot = tslot[t / 3];

        float sx0 = (cpos[i0].x - rcx) * scale + ow * 0.5f;
        float sy0 = oh * 0.5f - (cpos[i0].y - rcy) * scale;
        float sz0 = cpos[i0].z;

        float sx1 = (cpos[i1].x - rcx) * scale + ow * 0.5f;
        float sy1 = oh * 0.5f - (cpos[i1].y - rcy) * scale;
        float sz1 = cpos[i1].z;

        float sx2 = (cpos[i2].x - rcx) * scale + ow * 0.5f;
        float sy2 = oh * 0.5f - (cpos[i2].y - rcy) * scale;
        float sz2 = cpos[i2].z;

        float area = edge(sx0, sy0, sx1, sy1, sx2, sy2);
        if (std::abs(area) < 1e-5f) continue;

        int x0 = std::max(0, (int)std::floor(std::min({sx0, sx1, sx2})));
        int x1 = std::min((int)ow - 1, (int)std::ceil(std::max({sx0, sx1, sx2})));
        int y0 = std::max(0, (int)std::floor(std::min({sy0, sy1, sy2})));
        int y1 = std::min((int)oh - 1, (int)std::ceil(std::max({sy0, sy1, sy2})));

        if (slot == 2) {
            // Single-layer translucent mannequin z-buffer pre-pass
            for (int py = y0; py <= y1; ++py) {
                for (int px = x0; px <= x1; ++px) {
                    float cxp = px + 0.5f, cyp = py + 0.5f;
                    float w0 = edge(sx1, sy1, sx2, sy2, cxp, cyp) / area;
                    float w1 = edge(sx2, sy2, sx0, sy0, cxp, cyp) / area;
                    float w2 = edge(sx0, sy0, sx1, sy1, cxp, cyp) / area;
                    if (w0 < -1e-4f || w1 < -1e-4f || w2 < -1e-4f) continue;

                    float z = w0 * sz0 + w1 * sz1 + w2 * sz2;
                    uint32_t pidx = (uint32_t)py * ow + (uint32_t)px;
                    if (z <= z_mannequin[pidx]) continue;

                    z_mannequin[pidx] = z;
                    Vec3 n = norm({
                        w0 * cnrm[i0].x + w1 * cnrm[i1].x + w2 * cnrm[i2].x,
                        w0 * cnrm[i0].y + w1 * cnrm[i1].y + w2 * cnrm[i2].y,
                        w0 * cnrm[i0].z + w1 * cnrm[i1].z + w2 * cnrm[i2].z,
                    });
                    float d1 = std::max(0.0f, std::abs(dot(n, light1)));
                    float d2 = std::max(0.0f, std::abs(dot(n, light2)));
                    m_lum[pidx] = std::min(1.15f, 0.35f + 0.60f * d1 + 0.25f * d2);
                }
            }
            continue;
        }

        const uint8_t* active_tex = (slot == 1 && tw1 > 0 && th1 > 0) ? tex1.data() : tex0.data();
        uint32_t active_tw = (slot == 1 && tw1 > 0 && th1 > 0) ? tw1 : tw0;
        uint32_t active_th = (slot == 1 && tw1 > 0 && th1 > 0) ? th1 : th0;

        float u0 = uv[i0 * 2], v0 = uv[i0 * 2 + 1];
        float u1 = uv[i1 * 2], v1 = uv[i1 * 2 + 1];
        float u2 = uv[i2 * 2], v2 = uv[i2 * 2 + 1];

        for (int py = y0; py <= y1; ++py) {
            for (int px = x0; px <= x1; ++px) {
                float cxp = px + 0.5f, cyp = py + 0.5f;
                float w0 = edge(sx1, sy1, sx2, sy2, cxp, cyp) / area;
                float w1 = edge(sx2, sy2, sx0, sy0, cxp, cyp) / area;
                float w2 = edge(sx0, sy0, sx1, sy1, cxp, cyp) / area;
                if (w0 < -1e-4f || w1 < -1e-4f || w2 < -1e-4f) continue;

                float z = w0 * sz0 + w1 * sz1 + w2 * sz2;
                uint32_t pidx = (uint32_t)py * ow + (uint32_t)px;
                if (z <= z_opaque[pidx]) continue;

                float u = w0 * u0 + w1 * u1 + w2 * u2;
                float v = w0 * v0 + w1 * v1 + w2 * v2;

                float tr, tg, tb, ta;
                sample_bilinear(active_tex, active_tw, active_th, u, v, tr, tg, tb, ta);
                if (ta < 96.0f) continue;

                z_opaque[pidx] = z;

                Vec3 n = norm({
                    w0 * cnrm[i0].x + w1 * cnrm[i1].x + w2 * cnrm[i2].x,
                    w0 * cnrm[i0].y + w1 * cnrm[i1].y + w2 * cnrm[i2].y,
                    w0 * cnrm[i0].z + w1 * cnrm[i1].z + w2 * cnrm[i2].z,
                });
                float d1 = std::max(0.0f, std::abs(dot(n, light1)));
                float d2 = std::max(0.0f, std::abs(dot(n, light2)));
                float lum = std::min(1.22f, 0.45f + 0.55f * d1 + 0.22f * d2);

                uint32_t op = pidx * 4;
                out[op]     = (uint8_t)std::min(255.0f, tr * lum);
                out[op + 1] = (uint8_t)std::min(255.0f, tg * lum);
                out[op + 2] = (uint8_t)std::min(255.0f, tb * lum);
                out[op + 3] = 255;
            }
        }
    }

    // Composite translucent mannequin over background/occluded pixels (X-ray friendly).
    float inv_a = 1.0f - malpha;
    for (uint32_t pidx = 0; pidx < npix; ++pidx) {
        if (z_mannequin[pidx] <= -1e8f) continue;
        // Skip mannequin when opaque weapon is strictly in front of it.
        if (z_opaque[pidx] > z_mannequin[pidx] - 1e-4f) continue;
        uint32_t op = pidx * 4;
        float lum = m_lum[pidx];
        float cr = std::min(255.0f, mr * lum);
        float cg = std::min(255.0f, mg * lum);
        float cb = std::min(255.0f, mb * lum);
        float alpha = (z_opaque[pidx] > -1e8f) ? (malpha * 0.55f) : malpha;
        float ia = 1.0f - alpha;
        out[op]     = (uint8_t)std::min(255.0f, out[op] * ia + cr * alpha);
        out[op + 1] = (uint8_t)std::min(255.0f, out[op + 1] * ia + cg * alpha);
        out[op + 2] = (uint8_t)std::min(255.0f, out[op + 2] * ia + cb * alpha);
    }

    std::fwrite(out.data(), 1, out.size(), stdout);
    return 0;
}
