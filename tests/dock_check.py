from pathlib import Path
vert='#version 300 es\nprecision highp float;\nprecision highp int;\nuniform int kind;\nuniform int stage;\nuniform vec4 motion; // seconds, angular offset, tilt response, opening\nuniform vec4 viewInfo; // aspect, pressing, spin speed, spare\nout vec3 pos;\nout vec3 norm;\nout vec3 tangent;\nout vec2 xy;\nout float radius;\nout vec2 mote;\nconst float TAU=6.2831853;\nconst vec3 lightDir=vec3(-.5367,.6485,.5397);\nvec3 projectLight(vec3 p){\n    vec3 l=normalize(lightDir), side=normalize(cross(vec3(0,1,0),l));\n    return vec3(dot(side,p)/2.2,dot(cross(l,side),p)/2.2,-dot(l,p)/3.);\n}\nfloat hash(vec2 p){\n    vec3 x=fract(vec3(p.xyx)*vec3(.1031,.1030,.0973));\n    x+=dot(x,x.yzx+33.33);\n    return fract((x.x+x.y)*x.z);\n}\nfloat noise(vec2 v){\n    vec2 i=floor(v),w=fract(v); w=w*w*(3.-2.*w);\n    return mix(mix(hash(i),hash(i+vec2(1,0)),w.x),mix(hash(i+vec2(0,1)),hash(i+1.),w.x),w.y);\n}\n// Displaced basalt relief. The slopes are used for the dusting of metal.\nfloat terrain(vec2 q){\n    q=mat2(.82,.57,-.57,.82)*q;\n    float r=noise(q*2.6);\n    return -.68+.088*r+.056*noise(q*vec2(4.,10.)+r)+.025*noise(q*24.)+.014*noise(q*58.);\n}\nmat2 rot(float a){float c=cos(a),s=sin(a); return mat2(c,s,-s,c);}\nvec3 tilt(vec3 q){\n    q.yz=rot(.335+.072*sin(motion.x*.65)+motion.z*.23+1.13*(1.-motion.w))*q.yz;\n    q.xz=rot(-.195-.074*cos(motion.x*.51)+.29*(1.-motion.w))*q.xz;\n    return q;\n}\n// Lathe cross section. Each adjacent pair is swept into a separate ring.\nconst vec2 profile[15]=vec2[](\n vec2(.032,-.030),vec2(.032,.012),vec2(.038,.023),\n vec2(.295,.023),vec2(.309,.017),vec2(.321,.009),vec2(.365,.009),\n vec2(.374,.005),vec2(.946,.005),vec2(.969,.011),\n vec2(.987,.017),vec2(.997,.011),vec2(1.,.002),vec2(.999,-.020),vec2(.990,-.029));\nvoid main(){\n    int id=gl_VertexID,i=gl_InstanceID;\n    vec2 corner=vec2(float(id%2),float((id/2)%2));\n    xy=corner; norm=vec3(0,0,1); tangent=vec3(1,0,0); radius=0.; mote=vec2(0.);\n    pos=vec3(0.);\n    if(kind==3){gl_Position=vec4(corner*2.-1.,0.,1.);return;}\n    if(kind==1){\n        vec2 v=vec2(float(id/2),float(i+id%2))/128.*2.-1.;\n        vec2 q=v*vec2(1.23,1.23/viewInfo.x);\n        float h=terrain(q);\n        pos=vec3(q,h);\n        norm=normalize(vec3(h-terrain(q+vec2(.011,0)),h-terrain(q+vec2(0,.011)),.011));\n        xy=q;\n    }else if(kind==0){\n        vec2 section=profile[i+id%2],line=profile[i+1]-profile[i];\n        float angle=float(id/2)*(TAU/384.);\n        vec2 d=vec2(cos(angle),sin(angle));\n        radius=section.x;\n        xy=d*radius;\n        vec2 spun=rot(motion.y-.86*pow(1.-motion.w,2.))*d;\n        float lift=.80-.22*(1.-motion.w);\n        pos=tilt(vec3(spun*radius,section.y))*lift+vec3(0.,.015-.095*(1.-motion.w),.105);\n        norm=tilt(normalize(vec3(-spun*line.y,line.x)));\n        tangent=tilt(vec3(-spun.y,spun.x,0.));\n    }else{\n        float index=float(i);\n        vec3 seed=vec3(hash(vec2(index,17.)),hash(vec2(2.,index)),hash(vec2(index,97.)));\n        float phase=fract(seed.z+motion.x*(.035+.047*seed.y));\n        float burst=motion.w*(2.-motion.w);\n        float a=seed.x*TAU;\n        vec2 p=(.52+seed.y*.92)*vec2(cos(a),sin(a))*burst;\n        p+=vec2(.094*sin(13.*seed.x+motion.x*.52),phase*.56-.28);\n        vec2 off=corner*2.-1.;\n        pos=vec3(p+off*(.003+.010*pow(seed.y,5.)),.75*seed.x);\n        xy=off;\n        mote=vec2(sin(phase*3.14159)*(.44+.56*pow(.5+.5*sin(a*4.+motion.x*2.4),7.)),seed.y);\n    }\n    gl_Position=stage==1 ? vec4(projectLight(pos),1.) :\n        vec4(pos.x,pos.y*viewInfo.x,-pos.z*.27,(1.-pos.z/5.8)*(kind==1 ? 1. : max(1.,viewInfo.x)));\n}'.replace("pow(1.-motion.w,2.)","((1.-motion.w)*(1.-motion.w))")
frag='#version 300 es\nprecision highp float;\nprecision highp int;\nuniform int kind;\nuniform int stage;\nuniform vec4 motion;\nuniform vec4 viewInfo;\nuniform sampler2D stamp;\nuniform sampler2D room;\nuniform highp sampler2D shadowTex;\nin vec3 pos;\nin vec3 norm;\nin vec3 tangent;\nin vec2 xy;\nin float radius;\nin vec2 mote;\nout vec4 color;\nconst float PI=3.14159265;\nconst vec3 L=vec3(-.5367,.6485,.5397);\nfloat sat(float f){return clamp(f,0.,1.);}\nfloat grain(vec2 p){\n    vec3 v=fract(p.xyx*vec3(.1031,.0973,.1099));v+=dot(v,v.yzx+33.33);\n    return fract((v.x+v.y)*v.z);\n}\nvec3 lightCoord(vec3 p){\n    vec3 l=normalize(L), side=normalize(cross(vec3(0,1,0),l));\n    return .5+.5*vec3(dot(side,p)/2.2,dot(cross(l,side),p)/2.2,-dot(l,p)/3.);\n}\nfloat lit(vec3 coord){\n    return step(coord.z-.0038,texture(shadowTex,coord.xy).r);\n}\nfloat shadow(vec3 p){\n    vec3 c=lightCoord(p);\n    float value=0.;\n    for(int i=0;i<8;i++){\n        float a=float(i)*2.4;\n        value+=lit(c+vec3(vec2(cos(a),sin(a))*(.002+float(i)*.0015),0.));\n    }\n    return value*.125;\n}\n// A panoramic studio light probe baked once into a linear mipmapped texture.\nvec3 studio(vec2 uv){\n    vec2 q=(uv-.5)*vec2(2.*PI,PI);\n    vec3 d=vec3(cos(q.y)*sin(q.x),sin(q.y),cos(q.y)*cos(q.x));\n    float left=exp(-pow(abs(d.x+.46)*6.,4.)-pow(abs(d.y-.4)*1.3,4.))*smoothstep(-.2,.45,d.z);\n    float rim=exp(-pow(abs(d.y+.63)*9.,2.))*smoothstep(-.12,.5,d.x);\n    float edge=pow(sat(dot(d,normalize(vec3(1.,.5,.12)))),24.);\n    return vec3(.009,.0095,.011)+vec3(1.,.87,.68)*left*.77+vec3(.54,.68,1.)*rim*.62+\n        vec3(1.,.95,.87)*edge*.72+vec3(.28,.24,.2)*pow(sat(d.y),4.);\n}\nvec3 ibl(vec3 d,float roughness){\n    vec2 uv=vec2(atan(d.x,d.z)*(.5/PI)+.5,asin(clamp(d.y,-1.,1.))/PI+.5);\n    return textureLod(room,uv,roughness*5.).rgb*3.2;\n}\n// GGX normal distribution, Smith visibility and Schlick Fresnel.\nvec3 brdf(vec3 n,vec3 v,vec3 l,vec3 base,float metal,float rough){\n    vec3 h=normalize(l+v);\n    float nv=max(.001,dot(n,v)),nl=max(.0,dot(n,l)),nh=sat(dot(n,h));\n    float a2=rough*rough*rough*rough;\n    float d=nh*nh*(a2-1.)+1.;\n    float D=a2/(PI*d*d+.00001);\n    float k=(rough+1.)*(rough+1.)*.125;\n    float vis=.25/((nv*(1.-k)+k)*(nl*(1.-k)+k));\n    vec3 f0=mix(vec3(.04),base,metal);\n    vec3 f=mix(f0,vec3(1.),pow(1.-sat(dot(v,h)),5.));\n    return nl*(D*vis*f+(1.-f)*(1.-metal)*base/PI);\n}\nfloat shaft(vec3 q,vec3 eye){\n    // Low sample count, jittered in screen space, clipped by the actual shadow map.\n    float sum=0.;\n    float jit=grain(gl_FragCoord.xy);\n    for(int i=0;i<8;i++){\n        vec3 p=q+eye*((float(i)+jit)*.16);\n        float width=dot(p.xy,vec2(.76,.65))+.21+.11*p.z;\n        sum+=lit(lightCoord(p))*exp(-width*width*14.)*exp(-2.*abs(p.z));\n    }\n    return sum*.125*smoothstep(-.38,1.0,q.y);\n}\nvec3 finish(vec3 c){\n    c=max(c,vec3(0.));\n    vec3 film=(c*(2.51*c+.03))/(c*(2.43*c+.59)+.14);\n    return pow(clamp(film,0.,1.),vec3(.45455));\n}\nfloat ring(float r,float a,float w){return 1.-smoothstep(w,w+.0017,abs(r-a));}\nvoid main(){\n    if(stage==1){color=vec4(1.);return;}\n    if(kind==3){color=vec4(studio(xy),1.);return;}\n    if(kind==2){\n        float g=exp(-dot(xy,xy)*4.4);\n        color=vec4(vec3(1.,.77,.39)*g*mote.x*(.54+1.1*mote.y),1.);\n        return;\n    }\n    vec3 eye=normalize(vec3(.0,.0,5.8)-pos),n=normalize(norm);\n    float t=motion.x;\n    float fine=grain(floor(xy*825.));\n    vec3 c;\n    if(kind==1){\n        float slope=smoothstep(.15,.58,1.-n.z);\n        float lee=smoothstep(.25,.93,dot(n,L));\n        float flecks=smoothstep(.94,1.,fine)*slope*lee;\n        float s=shadow(pos);\n        float pool=exp(-dot(pos.xy+vec2(.45,-.35),pos.xy+vec2(.45,-.35))*.86);\n        vec3 stone=vec3(.018,.016,.015)*(.48+fine*.83)+vec3(.30,.165,.06)*flecks;\n        c=stone*.16+s*pool*(.17*stone*lee+brdf(n,eye,L,stone,.22,.74)*1.42);\n        c+=vec3(.25,.158,.082)*shaft(pos,eye);\n        c*=1.-.76*sat(length(pos.xy)*.58);\n    }else{\n        float r=radius;\n        vec3 gold=vec3(1.,.561,.168);\n        vec3 sun=normalize(vec3(-.49+.22*sin(t*.68),.68,.74));\n        bool paper=r<.30 && r>.037;\n        float ink=texture(stamp,vec2(xy.x,-xy.y)/.6+.5).r;\n        if(paper){\n            ink=max(ink,max(ring(r,.284,.0012),ring(r,.048,.001)));\n            vec3 base=mix((viewInfo.y>1.5?vec3(.03,.004,.004):vec3(.007,.006,.005))*(.65+.65*fine),gold,ink);\n            c=base*(.74+.22*n.y)+brdf(n,eye,sun,base,ink*.87,.49)*.21;\n            c+=ibl(reflect(-eye,n),.36)*(.008+ink*.36)*mix(vec3(1.),gold,ink);\n        }else{\n            vec3 tanAxis=normalize(tangent);\n            bool groove=r>.372 && r<.955;\n            float cut=.5+.5*cos(r*942.);\n            float ridges=.5+.5*cos(r*284.);\n            float track=max(max(ring(r,.462,.003),ring(r,.579,.002)),max(ring(r,.713,.002),ring(r,.839,.002)));\n            track=max(track,max(ring(r,.941,.002),ring(r,.36,.002)));\n            float rough=groove?.34:.24;\n            vec3 blade=normalize(vec3(.37+.26*cos(.84*t),-.41,.66));\n            vec3 axle=normalize(cross(tanAxis,n));\n            vec3 basis=normalize(vec3(.57+.29*sin(t*.61),.75+.36*cos(t*.47),.12));\n            float a=abs(dot(tanAxis,basis));\n            float b=abs(dot(tanAxis,normalize(vec3(.69,.72*sin(t*.54+.85)-.74,.14))));\n            float arc=exp(-a*a*6.);\n            float second=exp(-b*b*12.);\n            float sheen=exp(-a*a*85.)+.6*exp(-b*b*175.);\n            float glow=.039+.93*arc+.49*second+.84*sheen;\n            vec3 reflectDir=reflect(-eye,n);\n            vec3 env=ibl(normalize(reflectDir+.23*tanAxis*sin(r*51.)),rough);\n            vec3 spec=brdf(n,eye,sun,gold,.985,rough)*.48+brdf(n,eye,blade,gold,.96,rough)*.24;\n            float band=groove?(.71+.17*cut+.10*ridges+.12*fine):.94;\n            if(groove) band*=.74+.26*(.5+.5*cos(90.*r+sin(24.*r)));\n            c=gold*glow*band*(groove?.79:.57)+min(spec,vec3(.34,.17,.04))*(.015+.115*glow)+gold*env*.082;\n            c*=.71+.29*pow(abs(dot(axle,eye)),2.);\n            if(!groove) c+=gold*env*.30;\n            c+=vec3(.51,.4,.28)*sheen*sheen*.66;\n            c*=1.-.64*track;\n            c+=gold*1.5*(ring(r,.988,.002)+ring(r,.306,.002)+ring(r,.038,.001));\n            if(r<.035 || r>.996)c*=.26;\n            c*=.72+.27*smoothstep(-.6,.78,pos.y-pos.x);\n            float glint=exp(-pow(abs(dot(xy,vec2(.89,.46))-(motion.w*3.55-1.76))*5.,2.));\n            c+=vec3(1.,.83,.57)*glint*1.5;\n        }\n        c*=.18+.82*smoothstep(0.,.68,motion.w);\n    }\n    vec3 rgb=finish(c);\n    rgb+=vec3((grain(gl_FragCoord.xy)-.5)*.012);\n    color=vec4(rgb,1.);\n}'
def pair(name,ids=False):
    v0=vert.split('    if(kind==3)')[0]
    v0=v0.replace('uniform int kind;','').replace('uniform int stage;','')
    v1=vert.split('    if(kind==1){')[1].split('    }else if(kind==0){')[0]
    v2=vert.split('    }else if(kind==0){')[1].split('    }else{')[0]
    v3=vert.split('    }else{')[1].split('    }\n    gl_Position=stage')[0]
    common=frag.split('void main(){')[0].replace('uniform int kind;','').replace('uniform int stage;','')
    if name=='room':
        return v0+'    gl_Position=vec4(corner*2.-1.,0.,1.);\n}',common+'void main(){ color=vec4(studio(xy),1.); }'
    if name=='depth':
        return v0+v2+'    gl_Position=vec4(projectLight(pos),1.);\n}', '#version 300 es\nprecision highp float;\nout vec4 color;\nvoid main(){color=vec4(1.);}'
    v=v0+{'floor':v1,'wax':v2,'dust':v3}[name]
    v+='    gl_Position=vec4(pos.x,pos.y*viewInfo.x,-pos.z*.27,(1.-pos.z/5.8)*'+('1.' if name=='floor' else 'max(1.,viewInfo.x)')+');\n}'
    if name=='dust':
        return v,common+'void main(){\n'+frag.split('    if(kind==2){')[1].split('        return;')[0]+'}'
    setup=frag[frag.index('    vec3 eye=normalize'):frag.index('    if(kind==1){')]
    floor=frag.split('    if(kind==1){')[1].split('    }else{')[0]
    wax=frag[frag.index('        float r=radius;'):frag.index('    }\n    vec3 rgb=finish')]
    return v,common+'void main(){\n'+setup+(floor if name=='floor' else wax)+frag[frag.index('    vec3 rgb=finish'):]
keys=['room','depth','floor','wax','dust']
def variants(v,f,flag):
    if flag in [0,1,2,3,4]:
        v=v[:v.index('const vec2 profile')] + """vec2 prof(int id) {
             if (id<=0)return vec2(.032,-.030);
             if (id==1)return vec2(.032,.012);
             if (id==2)return vec2(.038,.023);
             if (id==3)return vec2(.295,.023);
             if (id==4)return vec2(.309,.017);
             if (id==5)return vec2(.321,.009);
             if (id==6)return vec2(.365,.009);
             if (id==7)return vec2(.374,.005);
             if (id==8)return vec2(.946,.005);
             if (id==9)return vec2(.969,.011);
             if (id==10)return vec2(.987,.017);
             if (id==11)return vec2(.997,.011);
             if (id==12)return vec2(1.,.002);
             if (id==13)return vec2(.999,-.020);
             return vec2(.990,-.029);
        }\n""" + v[v.index('void main(){'):]
        v=v.replace('profile[i+id%2]','prof(i+id%2)').replace('profile[i+1]','prof(i+1)').replace('profile[i]','prof(i)')
    if flag in [1,3]:
        v=v.replace("uniform vec4 motion;", "const vec4 motion=vec4(2.,0.,0.,1.);").replace("uniform vec4 viewInfo;", "const vec4 viewInfo=vec4(.826,1.,0.,0.);")
        f=f.replace("uniform vec4 motion;", "const vec4 motion=vec4(2.,0.,0.,1.);").replace("uniform vec4 viewInfo;", "const vec4 viewInfo=vec4(.826,1.,0.,0.);")
    if flag in [2,3]:
        v=v.replace('vec2 section=prof(i+id%2),line=prof(i+1)-prof(i);','vec2 section=vec2(.03+.069*float(i+id%2),.01),line=vec2(1.,0.);')
        if 'rgb=finish' in f:
            f=f.split('void main(){')[0]+'void main(){ color=vec4('+('1.,.6,.12' if 'float r=radius' in f else '.1,.08,.06')+',1.); }'
    if flag==4:
        v=v.replace('uniform vec4 motion;','layout(location=0) in float samples;\nlayout(location=1) in float copies;\nuniform vec4 motion;').replace('gl_VertexID,i=gl_InstanceID','int(samples+.1),i=int(copies+.1)')
    if flag==5:
        v=v.replace("uniform vec4 motion;", "const vec4 motion=vec4(2.,0.,0.,1.);").replace("uniform vec4 viewInfo;", "const vec4 viewInfo=vec4(.826,1.,0.,0.);")
        f=f.replace("uniform vec4 motion;", "const vec4 motion=vec4(2.,0.,0.,1.);").replace("uniform vec4 viewInfo;", "const vec4 viewInfo=vec4(.826,1.,0.,0.);")
    return v,f
def build():
    c='#include <EGL/egl.h>\n#include <GLES3/gl3.h>\n#include <stdio.h>\n#include <stdlib.h>\n#include <math.h>\nvoid ck(int i){int e=glGetError();if(e) printf("GL %d: %x\\n",i,e);}\nGLint prog,kind,stage,motion,info;\nvoid shader(int type,const char *s){\n    GLuint id=glCreateShader(type);\n    glShaderSource(id,1,&s,0);glCompileShader(id);\n    char msg[4096]={};glGetShaderInfoLog(id,4095,0,msg);puts(msg);\n    glAttachShader(prog,id);\n}\nvoid seti(const char* name,int value){glUniform1i(glGetUniformLocation(prog,name),value);}\nvoid draw(int k,int count,int n){glUniform1i(kind,k);glDrawArraysInstanced(GL_TRIANGLE_STRIP,0,count,n);ck(k);}\nGLuint tex(int id,int w,int h,bool depth=false){\n    GLuint t;glGenTextures(1,&t);glActiveTexture(GL_TEXTURE0+id);glBindTexture(GL_TEXTURE_2D,t);\n    for(int a=GL_TEXTURE_WRAP_S;a<=GL_TEXTURE_WRAP_T;a++) glTexParameteri(GL_TEXTURE_2D,a,GL_CLAMP_TO_EDGE);\n    for(int a=GL_TEXTURE_MAG_FILTER;a<=GL_TEXTURE_MIN_FILTER;a++) glTexParameteri(GL_TEXTURE_2D,a,depth?GL_NEAREST:GL_LINEAR);\n    glTexImage2D(GL_TEXTURE_2D,0,depth?GL_DEPTH_COMPONENT16:GL_RGBA8,w,h,0,depth?GL_DEPTH_COMPONENT:GL_RGBA,depth?GL_UNSIGNED_SHORT:GL_UNSIGNED_BYTE,0);return t;\n}\nGLuint fbo(GLuint t,bool depth=false){\n    GLuint f;glGenFramebuffers(1,&f);glBindFramebuffer(GL_FRAMEBUFFER,f);\n    glFramebufferTexture2D(GL_FRAMEBUFFER,depth?GL_DEPTH_ATTACHMENT:GL_COLOR_ATTACHMENT0,GL_TEXTURE_2D,t,0);\n    if(depth){GLenum no=0;glDrawBuffers(1,&no);glReadBuffer(0);}\n    printf("FBO %x\\n",glCheckFramebufferStatus(GL_FRAMEBUFFER));return f;\n}\nvoid mip(){glGenerateMipmap(GL_TEXTURE_2D);glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_LINEAR_MIPMAP_LINEAR);}\nfloat floats[1024];\nint main(int argc,char** argv){\n    int w=540,h=654;\n    auto d=eglGetDisplay(EGL_DEFAULT_DISPLAY);if(!eglInitialize(d,0,0))return 7;\n    int attrs[]={EGL_RED_SIZE,8,EGL_GREEN_SIZE,8,EGL_BLUE_SIZE,8,EGL_DEPTH_SIZE,16,EGL_SURFACE_TYPE,EGL_PBUFFER_BIT,EGL_RENDERABLE_TYPE,64,EGL_NONE};\n    EGLConfig cfg;int n;eglChooseConfig(d,attrs,&cfg,1,&n);\n    int ver[]={EGL_CONTEXT_CLIENT_VERSION,3,EGL_NONE};\n    auto ctx=eglCreateContext(d,cfg,0,ver);\n    int dim[]={EGL_WIDTH,w,EGL_HEIGHT,h,EGL_NONE};\n    auto surface=eglCreatePbufferSurface(d,cfg,dim);\n    if(!eglMakeCurrent(d,surface,surface,ctx)){printf("%x\\n",eglGetError());return 4;}\n    printf("%s %s\\n",glGetString(GL_RENDERER),glGetString(GL_VERSION));\n    prog=glCreateProgram();\n    shader(GL_VERTEX_SHADER,argc==1?R"SS(VERT)SS":R"SS(ALTERNATE)SS");\n    shader(GL_FRAGMENT_SHADER,R"SS(FRAG)SS");\n    glLinkProgram(prog);char msg[4096]={};glGetProgramInfoLog(prog,4095,0,msg);puts(msg);glUseProgram(prog);\n    kind=glGetUniformLocation(prog,"kind");stage=glGetUniformLocation(prog,"stage");\n    motion=glGetUniformLocation(prog,"motion");info=glGetUniformLocation(prog,"viewInfo");\n    printf("uniform %d %d %d %d\\n",kind,stage,motion,info);\n    GLuint vao;glGenVertexArrays(1,&vao);glBindVertexArray(vao);\n    if(argc>1){\n        for(int i=0;i<1024;i++)floats[i]=i;\n        GLuint a;glGenBuffers(1,&a);glBindBuffer(GL_ARRAY_BUFFER,a);glBufferData(GL_ARRAY_BUFFER,sizeof(floats),floats,GL_STATIC_DRAW);\n        for(int i=0;i<2;i++){glEnableVertexAttribArray(i);glVertexAttribPointer(i,1,GL_FLOAT,false,0,0);glVertexAttribDivisor(i,i);}\n    }\n    tex(0,128,128);mip(); seti("stamp",0);seti("room",1);seti("shadowTex",2);\n    auto studio=tex(1,512,256);fbo(studio);\n    glBindTexture(GL_TEXTURE_2D,0);glViewport(0,0,512,256);draw(3,4,1);glBindFramebuffer(GL_FRAMEBUFFER,0);glBindTexture(GL_TEXTURE_2D,studio);mip();\n    auto t=tex(2,512,512,true);auto f=fbo(t,true);\n    glEnable(GL_DEPTH_TEST);ck(11);\n    auto rgb=(unsigned char*)malloc(w*h*4);\n    for(int j=0;j<4;j++){\n        float p=j>1?1.f:float(j)*.38f;\n        glUniform4f(motion,j*1.5,.16,0,p);glUniform4f(info,(float)w/h,1,0,0);\n        if(argc>=3){\n            float m[]={j*1.5f,.16f,0,p},i[]={(float)w/h,1,0,0};glUniform4fv(motion,1,m);glUniform4fv(info,1,i);\n        }\n        glGetUniformfv(prog,motion,floats);glGetUniformfv(prog,info,floats+4);\n        printf("motion %.2f %.2f %.2f %.2f aspect %.3f\\n",floats[0],floats[1],floats[2],floats[3],floats[4]);\n        glUniform1i(stage,1);glBindFramebuffer(GL_FRAMEBUFFER,f);\n        glActiveTexture(GL_TEXTURE2);glBindTexture(GL_TEXTURE_2D,0);glViewport(0,0,512,512);glClear(GL_DEPTH_BUFFER_BIT);\n        draw(0,770,14);glBindFramebuffer(GL_FRAMEBUFFER,0);glBindTexture(GL_TEXTURE_2D,t);glUniform1i(stage,0);\n        glViewport(0,0,w,h);glClear(GL_COLOR_BUFFER_BIT|GL_DEPTH_BUFFER_BIT);\n        draw(1,258,128);draw(0,770,14);glEnable(GL_BLEND);glBlendFunc(1,1);glDepthMask(false);\n        draw(2,4,96);glDepthMask(true);glDisable(GL_BLEND);\n        glReadPixels(0,0,w,h,GL_RGBA,GL_UNSIGNED_BYTE,rgb);ck(44);\n        int nz=0,gold=0,top=0;\n        for(int i=0;i<w*h*4;i+=4){nz+=rgb[i]>0;gold+=rgb[i]-rgb[i+2]>60; if(rgb[i]>top)top=rgb[i];}\n        printf("Frame %d nonzero %d gold %d peak %d\\n",j,nz,gold,top);\n    }\n}\n'
    c=c.replace("GLint prog,kind,stage,motion,info;", "GLint prog,kind,stage,motion,info; GLuint sets[5];")
    c=c[:c.index('void draw(')]+'''float t0=0,phase=0;
void draw(int k,int count,int n){
    prog=sets[k];glUseProgram(prog);
    glUniform4f(glGetUniformLocation(prog,"motion"),t0,0.16,0,phase);
    glUniform4f(glGetUniformLocation(prog,"viewInfo"),540.f/654,1,0,0);
    glUniform4f(glGetUniformLocation(prog,"timeFrag"),t0,0.16,0,phase);
    glUniform4f(glGetUniformLocation(prog,"infoFrag"),540.f/654,1,0,0);
    seti("stamp",0);seti("room",1);seti("shadowTex",2);
    glDrawArraysInstanced(GL_TRIANGLE_STRIP,0,count,n);ck(k);
}
void setup(int k,const char *v,const char *f){
    prog=glCreateProgram();
    shader(GL_VERTEX_SHADER,v);shader(GL_FRAGMENT_SHADER,f);
    glLinkProgram(prog);char msg[4096]={};glGetProgramInfoLog(prog,4095,0,msg);if(msg[0])puts(msg);
    sets[k]=prog;
}
''' +c[c.index("GLuint tex("):]
    parts=[]
    for flag in range(6):
        parts.append(f"if(argc=={flag+1})"+"{")
        for i,n in enumerate(keys):
            v,f=variants(*pair(n),flag)
            parts.append('setup('+str(i)+',R"SS('+v+')SS",R"SS('+f+')SS");')
        parts.append("}")
    c=c[:c.index('    prog=glCreateProgram();',c.index("int main("))]+'\n'.join(parts)+'\n'+c[c.index("    GLuint vao;"):]
    c=c.replace('    if(argc>1){','    if(argc>2){').replace('seti("stamp",0);seti("room",1);seti("shadowTex",2);\n    auto studio','\n    auto studio')
    c=c.replace('draw(3,4,1);','draw(0,4,1);')
    c=c[:c.index('        glUniform4f(motion')]+'''        t0=j*1.5;phase=p;
        '''+c[c.index('glBindFramebuffer(GL_FRAMEBUFFER,f);',c.index('        glUniform1i(stage,1);')):]
    c=c.replace('draw(0,770,14);glBind','draw(1,770,14);glBind').replace('glUniform1i(stage,0);','')
    c=c.replace('draw(1,258,128);draw(0,770,14);','draw(2,258,128);draw(3,770,14);').replace('draw(2,4,96)','draw(4,4,96)')
    c=c.replace('j<4','j<3')
    return c
from pathlib import Path
import subprocess as sp
import os
cpp=Path(os.environ["RUNNER_TEMP"])/"probe.cpp"
body=build().replace('glDrawArraysInstanced(GL_TRIANGLE_STRIP,0,count,n);ck(k);',r'''
    if(k==3){
       float a[4]={};int l=glGetUniformLocation(prog,"motion");if(l>=0)glGetUniformfv(prog,l,a);
       printf("uMotion %d = %.2f/%.2f ",l,a[0],a[3]);int q=glGetUniformLocation(prog,"viewInfo");if(q>=0)glGetUniformfv(prog,q,a);
       printf("aspect %d = %.4f\n",q,a[0]);
    }
    glDrawArraysInstanced(GL_TRIANGLE_STRIP,0,count,n);ck(k);
''').replace('draw(2,258,128);draw(3,770,14);','if(argc!=3 && argc!=4)draw(2,258,128);draw(3,770,14);')
cpp.write_text(body)
root=Path(os.environ['ANDROID_HOME'])
cc=sorted(root.glob('ndk/*/toolchains/llvm/prebuilt/linux-x86_64/bin/x86_64-linux-android29-clang++'))[-1]
sp.run([cc,cpp,'-std=c++17','-O2','-lEGL','-lGLESv3','-static-libstdc++','-o','probe'],check=True)
sp.run(['adb','push','probe','/data/local/tmp/probe'],check=True)
for n in range(6):
    args=['p']*n
    print("DRAW",args,flush=True)
    sp.run(['adb','shell','/data/local/tmp/probe',*args],timeout=55,check=True)
