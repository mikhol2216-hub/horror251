"""GLSL-шейдеры: процедурные материалы, попиксельный свет, фонарик с тенями, туман, дождь, постобработка."""

SCENE_VERT = """
#version 330
uniform mat4 p3d_ProjectionMatrix;
uniform mat4 p3d_ViewMatrix;
uniform mat4 p3d_ModelMatrix;
uniform float time;
uniform vec4 wind; // x=сила
in vec4 p3d_Vertex;
in vec3 p3d_Normal;
in vec4 p3d_Color;
out vec3 wpos;
out vec3 wnor;
out vec3 opos;
out vec3 onor;
out vec4 vcol;
void main(){
    vec4 v = p3d_Vertex;
    int m = int(floor(p3d_Color.a * 25.5 + 0.5));
    vec4 w = p3d_ModelMatrix * v;
    if (m == 12) { // листва качается
        float s = wind.x * (0.05 + 0.04 * sin(time * 1.3 + w.x));
        w.x += sin(time * 1.7 + w.y * 0.7 + w.z * 0.3) * s * (v.z * 0.15 + 0.2);
        w.y += cos(time * 1.9 + w.x * 0.6) * s * 0.7 * (v.z * 0.15 + 0.2);
    }
    wpos = w.xyz;
    wnor = normalize(mat3(p3d_ModelMatrix) * p3d_Normal);
    opos = v.xyz;
    onor = p3d_Normal;
    vcol = p3d_Color;
    gl_Position = p3d_ProjectionMatrix * (p3d_ViewMatrix * w);
}
"""

SCENE_FRAG = """
#version 330
uniform float time;
uniform vec3 camPos;
uniform vec4 plights[6];
uniform vec4 pcols[6];
uniform vec4 pbmin[6];
uniform vec4 pbmax[6];
uniform vec4 wlights[3];
uniform float flash;
uniform vec4 fl_pos;
uniform vec4 fl_dir;
uniform vec4 fl_par;
uniform mat4 shadowMat;
uniform sampler2D shadowTex;
uniform vec4 quality;   // x=тени вкл, y=октавы, z=кол-во точечных, w=PCF
uniform vec4 fogp;      // rgb цвет, a плотность
uniform vec4 wetp;      // x=дождь (мокрые поверхности)
uniform vec4 p3d_ColorScale;
in vec3 wpos; in vec3 wnor; in vec3 opos; in vec3 onor; in vec4 vcol;
out vec4 fragColor;

float h21(vec2 p){ p = fract(p*vec2(123.34, 456.21)); p += dot(p, p+45.32); return fract(p.x*p.y); }
float vn(vec2 p){
    vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f);
    return mix(mix(h21(i), h21(i+vec2(1,0)), f.x), mix(h21(i+vec2(0,1)), h21(i+vec2(1,1)), f.x), f.y);
}
float fbm(vec2 p){
    float a = 0.5, s = 0.0;
    int o = int(quality.y);
    for (int i = 0; i < 5; i++){ if (i >= o) break; s += a*vn(p); p = p*2.03 + 7.1; a *= 0.5; }
    return s;
}

bool outdoors(vec3 p){
    return (p.x < -0.2 || p.x > 13.7 || p.y < -0.2 || p.y > 11.7) && p.x > -500.0 && p.x < 500.0;
}

// возвращает albedo, h=высота для bump, rough, spec
void material(int m, vec2 uv, vec3 base, out vec3 alb, out float hgt, out float rough, out float spec){
    hgt = 0.0; rough = 0.8; spec = 0.04; alb = base;
    if (m == 0 || m == 19){
        float n = fbm(uv*3.0); float g = fbm(uv*0.7+3.0);
        alb = base * (0.9 + 0.18*n) * (0.92 + 0.1*g);
        // потёки у потолка
        float st = smoothstep(0.6, 0.85, fbm(vec2(uv.x*1.3, 0.0)+9.0)) * smoothstep(0.0, 1.0, fract(wpos.z/3.0 + 0.001)) * 0.0;
        hgt = n*0.3; rough = 0.9;
    } else if (m == 1){
        float row = floor(uv.y/0.14);
        float r = h21(vec2(row, 3.7));
        float off = floor((uv.x + r*5.0)/ (1.4 + r)) ;
        float r2 = h21(vec2(row, off));
        float gapY = smoothstep(0.0, 0.012, fract(uv.y/0.14)) * smoothstep(0.0,0.012,1.0-fract(uv.y/0.14));
        float gapX = smoothstep(0.0, 0.012, fract((uv.x + r*5.0)/(1.4+r)) ) ;
        float grain = fbm(vec2(uv.x*1.5 + r2*30.0, uv.y*40.0));
        vec3 c = base * (0.65 + 0.7*r2) * (0.8 + 0.4*grain);
        alb = c * (0.35 + 0.65*gapY*gapX);
        hgt = grain*0.2 + (gapY*gapX)*0.5; rough = 0.45; spec = 0.12;
    } else if (m == 2){
        float st = smoothstep(0.35, 0.5, abs(fract(uv.x/0.2)-0.5));
        float n = fbm(uv*20.0);
        alb = base * (0.86 + 0.14*st) * (0.92+0.12*n);
        float dam = fbm(uv*1.1+5.0); alb *= 0.85 + 0.2*dam;
        hgt = st*0.15; rough = 0.9;
    } else if (m == 3){
        vec2 g = uv/0.3; vec2 f = fract(g); float id = h21(floor(g));
        float grout = smoothstep(0.0,0.03,f.x)*smoothstep(0.0,0.03,f.y)*smoothstep(0.0,0.03,1.0-f.x)*smoothstep(0.0,0.03,1.0-f.y);
        alb = mix(base*0.35, base*(0.92+0.1*id), grout) * (0.95+0.1*fbm(uv*6.0));
        hgt = grout*0.6; rough = mix(0.8, 0.12, grout); spec = mix(0.02,0.35,grout);
    } else if (m == 4){
        float n = vn(uv*180.0)*0.6 + vn(uv*60.0)*0.4;
        alb = base * (0.7 + 0.5*n) * (0.9+0.2*fbm(uv*2.0));
        hgt = n*0.8; rough = 1.0;
    } else if (m == 5 || m == 17){
        vec2 q = abs(onor.x) > 0.5 ? uv.yx : uv;
        float grain = fbm(vec2(q.x*3.0, q.y*45.0));
        alb = base * (0.72 + 0.55*grain);
        hgt = grain*0.15; rough = (m==17)? 0.35 : 0.5; spec = (m==17)? 0.12:0.08;
    } else if (m == 6){
        float br = vn(vec2(uv.x*200.0, uv.y*3.0));
        alb = base * (0.85+0.3*br); rough = 0.28; spec = 0.45; hgt = br*0.05;
    } else if (m == 7 || m == 21){
        float w = sin(uv.x*320.0)*sin(uv.y*320.0)*0.5+0.5; float n = fbm(uv*14.0);
        alb = base * (0.78+0.2*w) * (0.85+0.3*n);
        if (m == 21){ alb = base*(0.7+0.4*n); rough = 0.4; spec = 0.15; }
        hgt = w*0.4 + n*0.3; rough = 0.95;
    } else if (m == 9){
        float n = vn(uv*40.0)*0.5 + vn(uv*9.0)*0.5; float b = vn(uv*160.0);
        alb = mix(base*0.6, base*1.15, n) * (0.8+0.4*b); hgt = b*0.8; rough = 0.55; spec = 0.07;
    } else if (m == 10){
        float n = vn(uv*90.0); float s = vn(uv*400.0);
        alb = base * (0.6 + 0.6*n) * (0.7+0.5*s); hgt = s; rough = 0.7; spec = 0.05;
    } else if (m == 11){
        float n = fbm(vec2(uv.x*40.0, uv.y*3.0)); alb = base*(0.5+0.9*n); hgt = n; rough = 0.95;
    } else if (m == 12){
        float n = vn(uv*8.0 + opos.z) * 0.6 + vn(uv*24.0)*0.4;
        alb = base * (0.45 + 0.9*n); rough = 0.6; spec = 0.12; hgt = n;
    } else if (m == 13){
        float row = floor(uv.y/0.16);
        float f = fract(uv.y/0.16);
        float gr = smoothstep(0.0,0.07,f)*(1.0-0.5*smoothstep(0.85,1.0,f));
        float n = fbm(vec2(uv.x*2.0 + h21(vec2(row,1.0))*20.0, uv.y*20.0));
        alb = base*(0.75+0.35*n)*(0.45+0.55*gr); hgt = gr; rough = 0.6; spec = 0.06;
    } else if (m == 14){
        float row = floor(uv.y/0.2); float x = uv.x + (mod(row,2.0))*0.15;
        vec2 f = vec2(fract(x/0.3), fract(uv.y/0.2)); float id = h21(vec2(floor(x/0.3), row));
        alb = base*(0.55+0.6*id)*(0.5+0.5*smoothstep(0.0,0.2,f.y)); hgt = f.y; rough = 0.7;
    } else if (m == 15){
        alb = base; rough = 1.0; spec = 0.0;
    } else if (m == 18){
        alb = base; rough = 0.4; spec = 0.1;
    } else if (m == 22){
        float n = fbm(uv*30.0); alb = base*(0.85+0.2*n) * (0.9 + 0.1*fbm(uv*160.0)); rough = 0.9; hgt = n*0.2;
    } else if (m == 20){
        alb = base; rough = 0.5; spec = 0.05;
    } else {
        float n = fbm(uv*6.0); alb = base*(0.9+0.2*n); rough = 0.8;
    }
}

float shadowAt(vec3 p, float ndl){
    if (quality.x < 0.5) return 1.0;
    vec4 sc = shadowMat * vec4(p, 1.0);
    vec3 sp = sc.xyz / sc.w;
    if (sp.x < 0.0 || sp.x > 1.0 || sp.y < 0.0 || sp.y > 1.0 || sp.z > 1.0) return 1.0;
    float bias = 0.0012 + 0.003*(1.0-ndl);
    float ts = 1.0/quality.x;
    float s = 0.0; float cnt = 0.0;
    int k = int(quality.w);
    for (int x = -1; x <= 1; x++) for (int y = -1; y <= 1; y++){
        if (k == 0 && (x != 0 || y != 0)) continue;
        float d = texture(shadowTex, sp.xy + vec2(x,y)*ts*1.2).r;
        s += (sp.z - bias > d) ? 0.0 : 1.0; cnt += 1.0;
    }
    return s/cnt;
}

void main(){
    int m = int(floor(vcol.a * 25.5 + 0.5));
    vec3 N = normalize(wnor);
    vec3 an = abs(onor);
    vec2 uv = (an.z >= an.x && an.z >= an.y) ? opos.xy : (an.x >= an.y ? opos.yz : opos.xz);
    if (m == 13) uv = (an.z >= 0.7) ? opos.xy : (an.x >= an.y ? vec2(opos.y, opos.z) : vec2(opos.x, opos.z));
    vec3 V = normalize(camPos - wpos);
    float dist = length(camPos - wpos);
    bool out_ = outdoors(wpos);

    if (m == 8){ // стекло с каплями дождя
        vec2 g = wpos.xz + wpos.yz;
        float d = 0.0;
        for (int i = 0; i < 3; i++){
            vec2 q = g*(7.0 + float(i)*5.0);
            q.y += time*(0.15 + 0.08*float(i)) * wetp.x * step(0.3, h21(floor(q.xx)+float(i)));
            vec2 c = floor(q), f = fract(q) - 0.5;
            float r = h21(c + float(i)*13.0);
            d += smoothstep(0.17, 0.05, length(f*vec2(1.0,0.6))) * step(0.55, r) * wetp.x;
        }
        d = clamp(d, 0.0, 1.0);
        vec3 sky = vec3(0.01,0.012,0.02) + vec3(0.55,0.6,0.75)*flash*0.8;
        vec3 col = sky + d*(0.05 + 0.5*flash) + vec3(0.02)*pow(1.0-max(dot(N,V),0.0),3.0);
        float a = 0.45 + 0.4*d + 0.3*flash;
        fragColor = vec4(col, clamp(a,0.0,0.92));
        return;
    }
    if (m == 15 || m == 20 && false){
        vec3 e = vcol.rgb * p3d_ColorScale.rgb * 2.2;
        float fg = 1.0 - exp(-fogp.a*dist);
        fragColor = vec4(mix(e, fogp.rgb, fg*0.5), 1.0);
        return;
    }

    vec3 alb; float hgt, rough, spec;
    vec3 base = pow(vcol.rgb, vec3(2.2));
    material(m, uv, base, alb, hgt, rough, spec);
    if (m == 12){
        float lf = vn(uv*6.0 + opos.xy*2.0);
        if (lf < 0.33) discard;
    }
    // bump
    vec3 dpx = dFdx(wpos), dpy = dFdy(wpos);
    float dhx = dFdx(hgt), dhy = dFdy(hgt);
    vec3 r1 = cross(dpy, N), r2 = cross(N, dpx);
    float det = dot(dpx, r1);
    vec3 grad = sign(det) * (dhx*r1 + dhy*r2);
    N = normalize(abs(det)*N - grad*0.015);

    // мокрые наружные поверхности
    if (out_ && wetp.x > 0.01 && m != 12){
        alb *= 1.0 - 0.35*wetp.x; rough = mix(rough, 0.12, wetp.x*0.8); spec = mix(spec, 0.35, wetp.x);
    }

    float shin = mix(300.0, 6.0, rough);
    vec3 lit = vec3(0.0);
    float ambI = out_ ? 0.028 : 0.014;
    vec3 ambc = vec3(0.55, 0.62, 0.85) * ambI * (0.6 + 0.4*(N.z*0.5+0.5));
    lit += alb * ambc;

    int npl = int(quality.z);
    for (int i = 0; i < 6; i++){
        if (i >= npl) break;
        vec4 L = plights[i];
        if (L.w <= 0.0) continue;
        vec3 bmn = pbmin[i].xyz, bmx = pbmax[i].xyz;
        if (any(lessThan(wpos, bmn)) || any(greaterThan(wpos, bmx))) continue;
        vec3 d = L.xyz - wpos; float dl = length(d); vec3 Ld = d/dl;
        float att = clamp(1.0 - dl*dl/(L.w*L.w), 0.0, 1.0); att *= att / (1.0 + 0.35*dl*dl);
        float ndl = max(dot(N, Ld), 0.0);
        vec3 H = normalize(Ld + V);
        lit += pcols[i].rgb * pcols[i].a * att * (alb*ndl + spec*pow(max(dot(N,H),0.0), shin)*ndl*3.0);
    }
    // вспышки молний через окна
    if (flash > 0.001){
        for (int i = 0; i < 3; i++){
            vec4 L = wlights[i]; if (L.w <= 0.0) continue;
            vec3 d = L.xyz - wpos; float dl = length(d); vec3 Ld = d/dl;
            float att = clamp(1.0 - dl/L.w, 0.0, 1.0); att *= att;
            float ndl = max(dot(N, Ld), 0.0)*0.8 + 0.2;
            lit += vec3(0.65,0.72,1.0) * flash * att * alb * ndl * 3.0;
        }
        if (out_) lit += vec3(0.6,0.68,1.0) * flash * alb * (0.5 + 0.5*max(N.z,0.0)) * 1.4;
    }
    // фонарик
    if (fl_par.z > 0.5){
        vec3 d = fl_pos.xyz - wpos; float dl = length(d); vec3 Ld = d/dl;
        float cosA = dot(-Ld, fl_dir.xyz);
        float cone = smoothstep(fl_dir.w, fl_par.y, cosA);
        if (cone > 0.0){
            float ndl = max(dot(N, Ld), 0.0);
            float att = 1.0 / (1.0 + 0.06*dl*dl) * clamp(1.0 - dl/28.0, 0.0, 1.0);
            float sh = shadowAt(wpos, ndl);
            vec3 H = normalize(Ld + V);
            float edge = 0.88 + 0.12*vn(vec2(cosA*60.0, 1.0));
            vec3 fc = vec3(1.0, 0.93, 0.78) * fl_par.x * cone * att * sh * edge;
            lit += fc * (alb*ndl*3.2 + spec*pow(max(dot(N,H),0.0), shin)*ndl*6.0);
        }
    }
    // туман + рассеяние луча фонарика
    float fdens = fogp.a * (out_ ? 1.6 : 1.0);
    float fg = 1.0 - exp(-fdens * dist);
    vec3 fcol = fogp.rgb + vec3(0.4,0.45,0.6)*flash*0.35;
    if (fl_par.z > 0.5){
        vec3 vr = normalize(wpos - camPos);
        float ca = dot(vr, fl_dir.xyz);
        float beam = smoothstep(fl_dir.w - 0.06, 1.0, ca);
        fcol += vec3(0.8,0.75,0.6) * beam * beam * fl_par.x * 0.55;
    }
    vec3 col = mix(lit, fcol, fg);
    // тональная компрессия
    col = vec3(1.0) - exp(-col*1.25);
    col = pow(col, vec3(1.0/2.2));
    fragColor = vec4(col, 1.0);
}
"""

SHADOW_VERT = """
#version 330
uniform mat4 p3d_ModelViewProjectionMatrix;
in vec4 p3d_Vertex;
void main(){ gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex; }
"""
SHADOW_FRAG = """
#version 330
out vec4 fragColor;
void main(){ fragColor = vec4(1.0); }
"""

RAIN_VERT = """
#version 330
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelMatrix;
uniform float time;
uniform vec3 camPos;
uniform vec4 rainp; // x=интенсивность, y=ветер x, z=ветер y
in vec4 p3d_Vertex;   // xyz: локальная позиция в коробке, w: 0 верх/1 низ капли
in vec4 p3d_Color;
out float va;
out vec3 wp;
void main(){
    vec3 b = p3d_Vertex.xyz;
    float spd = 11.0 + p3d_Color.g*4.0;
    float zz = mod(b.z - time*spd, 26.0);
    vec3 p = vec3(b.x, b.y, zz) + vec3(0.0, 0.0, 0.0);
    p.xy += vec2(rainp.y, rainp.z) * (zz * 0.08);
    vec3 w = camPos + vec3(mod(p.x - camPos.x + 14.0, 28.0) - 14.0, mod(p.y - camPos.y + 14.0, 28.0) - 14.0, zz - 10.0 );
    float len = 0.45 * (1.0 - p3d_Vertex.w);
    w.z += (1.0 - p3d_Vertex.w) * 0.0;
    w.xy += vec2(rainp.y, rainp.z) * 0.03 * (1.0 - p3d_Vertex.w) * 3.0;
    w.z += len;
    wp = w;
    va = (p3d_Vertex.w < 0.5 ? 0.0 : 0.55) * step(p3d_Color.r, rainp.x);
    gl_Position = p3d_ModelViewProjectionMatrix * vec4(w, 1.0);
}
"""
RAIN_FRAG = """
#version 330
uniform float flash;
uniform vec3 camPos;
in float va; in vec3 wp;
out vec4 fragColor;
void main(){
    bool inside = wp.x > -0.1 && wp.x < 13.6 && wp.y > -0.1 && wp.y < 11.6 && wp.z < 8.5;
    bool deck = wp.x > 8.9 && wp.x < 13.6 && wp.y > 11.4 && wp.y < 14.6 && wp.z < 6.2;
    bool porch = wp.x > -0.5 && wp.x < 8.2 && wp.y > -2.6 && wp.y < 0.1 && wp.z < 3.0;
    if (inside || deck || porch) discard;
    float d = length(wp - camPos);
    float a = va * (0.35 + flash*1.2) * clamp(1.0 - d/16.0, 0.0, 1.0);
    fragColor = vec4(0.55, 0.62, 0.78, a * 0.6);
}
"""

DUST_VERT = """
#version 330
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform float time;
uniform vec3 camPos;
in vec4 p3d_Vertex;
in vec4 p3d_Color;
out vec3 wp;
out float sz;
void main(){
    vec3 b = p3d_Vertex.xyz;
    vec3 drift = vec3(sin(time*0.2 + b.y*3.0), cos(time*0.17 + b.x*2.0), sin(time*0.13 + b.z*4.0)) * 0.35;
    vec3 w = camPos + vec3(mod(b.x + drift.x - camPos.x + 4.0, 8.0) - 4.0, mod(b.y + drift.y - camPos.y + 4.0, 8.0) - 4.0, mod(b.z + drift.z - camPos.z + 1.5, 3.0) - 1.5);
    wp = w;
    gl_Position = p3d_ModelViewProjectionMatrix * vec4(w, 1.0);
    gl_PointSize = 2.5 + p3d_Color.r * 2.0;
}
"""
DUST_FRAG = """
#version 330
uniform vec4 fl_pos; uniform vec4 fl_dir; uniform vec4 fl_par;
in vec3 wp;
out vec4 fragColor;
void main(){
    vec2 c = gl_PointCoord - 0.5; float r = length(c);
    if (r > 0.5) discard;
    vec3 d = normalize(wp - fl_pos.xyz);
    float cone = smoothstep(fl_dir.w, fl_par.y, dot(d, fl_dir.xyz)) * fl_par.z * fl_par.x;
    float a = cone * (1.0 - r*2.0) * 0.6;
    fragColor = vec4(1.0, 0.95, 0.8, a);
}
"""

POST_VERT = """
#version 330
uniform mat4 p3d_ModelViewProjectionMatrix;
in vec4 p3d_Vertex;
in vec2 p3d_MultiTexCoord0;
out vec2 uv;
void main(){ gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex; uv = p3d_MultiTexCoord0; }
"""
BLUR_FRAG = """
#version 330
uniform sampler2D src;
uniform vec2 dir;
uniform float thresh;
in vec2 uv; out vec4 fragColor;
void main(){
    float w[5] = float[](0.227, 0.194, 0.121, 0.054, 0.016);
    vec3 c = vec3(0.0);
    for (int i = -4; i <= 4; i++){
        vec3 s = texture(src, uv + dir*float(i)*1.6).rgb;
        if (thresh > 0.0) s = max(s - vec3(thresh), 0.0);
        c += s * w[abs(i)];
    }
    fragColor = vec4(c, 1.0);
}
"""
POST_FRAG = """
#version 330
uniform sampler2D scene;
uniform sampler2D bloom;
uniform float time;
uniform vec4 pp;   // x=страх, y=bloom вкл, z=aa, w=зерно
uniform vec4 pp2;  // x=урон/вспышка, y=fade (0 чёрный..1), z=виньетка
uniform vec2 texel;
in vec2 uv; out vec4 fragColor;
float rnd(vec2 p){ return fract(sin(dot(p, vec2(12.9898,78.233)))*43758.5453); }
float luma(vec3 c){ return dot(c, vec3(0.299,0.587,0.114)); }
void main(){
    vec2 c = uv - 0.5;
    float fear = pp.x;
    vec2 off = c * (0.0025 + 0.012*fear) * length(c)*2.0;
    vec2 u2 = uv - c*fear*0.015*sin(time*1.3);
    vec3 col;
    col.r = texture(scene, u2 + off).r;
    col.g = texture(scene, u2).g;
    col.b = texture(scene, u2 - off).b;
    if (pp.z > 0.5){ // лёгкий FXAA
        float lc = luma(col);
        float ln = luma(texture(scene, uv + vec2(0.0, texel.y)).rgb);
        float ls = luma(texture(scene, uv - vec2(0.0, texel.y)).rgb);
        float le = luma(texture(scene, uv + vec2(texel.x, 0.0)).rgb);
        float lw = luma(texture(scene, uv - vec2(texel.x, 0.0)).rgb);
        float mx = max(max(ln,ls),max(max(le,lw),lc)), mn = min(min(ln,ls),min(min(le,lw),lc));
        if (mx - mn > max(0.05, mx*0.125)){
            vec3 a = texture(scene, uv + vec2(texel.x*0.5, texel.y*0.5)).rgb + texture(scene, uv - vec2(texel.x*0.5, texel.y*0.5)).rgb
                   + texture(scene, uv + vec2(texel.x*0.5, -texel.y*0.5)).rgb + texture(scene, uv + vec2(-texel.x*0.5, texel.y*0.5)).rgb;
            col = mix(col, a*0.25, 0.6);
        }
    }
    if (pp.y > 0.5) col += texture(bloom, uv).rgb * 0.8;
    // цветокоррекция: холодные тени, обеднённый цвет
    float l = luma(col);
    col = mix(vec3(l), col, 0.85 - 0.3*fear);
    col *= vec3(0.96, 1.0, 1.06);
    // виньетка
    float vg = smoothstep(0.95, 0.25, length(c)*(1.0+0.5*fear)) ;
    col *= mix(1.0, vg, pp2.z + 0.4*fear);
    // зерно
    col += (rnd(uv*vec2(1920.0,1080.0) + fract(time)*100.0) - 0.5) * pp.w * (0.04 + 0.06*fear);
    // удар/вспышка
    col = mix(col, vec3(0.5,0.0,0.0), pp2.x*0.6);
    col *= pp2.y;
    fragColor = vec4(col, 1.0);
}
"""
