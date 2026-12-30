#pragma once
#include "core.hpp"
#include <cstdio>
#include <cstdlib>
#include <map>
#include <string>
namespace gs {
struct Json {
    double num = 0;
    std::string str;
    std::vector<Json> arr;
    std::map<std::string, Json> obj;  // just enough JSON for cams.json / .pbin headers
    const Json& operator[](const char* k) const {
        static Json z;
        auto i = obj.find(k);
        return i == obj.end() ? z : i->second;
    }
    static Json parse(const char*& p) {
        auto ws = [&] {
            while (*p && strchr(" \n\r\t,:", *p))
                p++;
        };
        ws();
        Json j;
        if (*p == '{') {
            p++;
            for (ws(); *p && *p != '}'; ws()) {
                Json k = parse(p);
                j.obj[k.str] = parse(p);
            }
            p++;
        } else if (*p == '[') {
            p++;
            for (ws(); *p && *p != ']'; ws())
                j.arr.push_back(parse(p));
            p++;
        } else if (*p == '"') {
            p++;
            while (*p && *p != '"') {
                if (*p == '\\')
                    p++;
                j.str += *p++;
            }
            p++;
        } else if (isalpha(*p)) {
            j.num = *p == 't';
            while (isalpha(*p))
                p++;
        } else {
            char* e;
            j.num = strtod(p, &e);
            p = e == p ? p + 1 : e;
        }
        return j;
    }
};
inline std::string slurp(const std::string& f) {
    FILE* h = fopen(f.c_str(), "rb");
    if (!h) {
        fprintf(stderr, "cannot open %s\n", f.c_str());
        exit(1);
    }
    std::string s;
    char b[65536];
    size_t n;
    while ((n = fread(b, 1, sizeof b, h)))
        s.append(b, n);
    fclose(h);
    return s;
}
struct View {
    std::string name, split, cat;
    Camera K;
};
inline std::vector<View> loadCams(const std::string& f) {
    std::string s = slurp(f);
    const char* p = s.c_str();
    Json j = Json::parse(p);
    std::vector<View> o;
    for (auto& v : j["views"].arr) {
        View w;
        w.name = v["name"].str;
        w.split = v["split"].str;
        w.cat = v["cat"].str;
        Camera& K = w.K;
        K.w = (int)v["w"].num;
        K.h = (int)v["h"].num;
        K.fx = v["fx"].num;
        K.fy = v["fy"].num;
        K.cx = v["cx"].num;
        K.cy = v["cy"].num;
        for (int i = 0; i < 3; i++) {
            for (int k = 0; k < 3; k++)
                K.R[3 * i + k] = v["R"].arr[i].arr[k].num;
            K.t[i] = v["t"].arr[i].num;
            K.c[i] = v["pos"].arr[i].num;
        }
        o.push_back(w);
    }
    return o;
}
using Cloud = std::vector<float>;  // n * NP
inline void saveCloud(const std::string& f, const Cloud& c) {
    std::string t = f + ".tmp";
    FILE* h = fopen(t.c_str(), "wb");
    uint32_t hd[4] = {0x31505347, (uint32_t)(c.size() / NP), NP, 0};
    fwrite(hd, 4, 4, h);
    fwrite(c.data(), 4, c.size(), h);
    fclose(h);
    rename(t.c_str(), f.c_str());
}
inline Cloud loadCloud(const std::string& f) {
    std::string s = slurp(f);
    uint32_t hd[4];
    memcpy(hd, s.data(), 16);
    if (hd[0] != 0x31505347 || hd[2] != NP) {
        fprintf(stderr, "bad cloud %s\n", f.c_str());
        exit(1);
    }
    Cloud c((size_t)hd[1] * NP);
    memcpy(c.data(), s.data() + 16, c.size() * 4);
    return c;
}
}  // namespace gs
