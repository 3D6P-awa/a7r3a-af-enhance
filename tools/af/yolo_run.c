/* yolo_run.c — compact NEON fp32 interpreter for extracted yolov8n@320 graph.
 * Weights int8 in yolo_weights.bin, dequant at init. Shapes propagated at init.
 * Desktop test: malloc arena + load bin. On-device: swap allocator to mmap.
 */
#ifdef __ARM_NEON
typedef unsigned long size_t;
void *malloc(size_t); void free(void *); void *memcpy(void *, const void *, size_t);
float expf(float);
typedef struct _IO_FILE FILE;
FILE *fopen(const char *, const char *);
size_t fread(void *, size_t, size_t, FILE *);
int fclose(FILE *);
#else
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#endif
#include "yolo_graph.h"
#ifdef __ARM_NEON
#include <arm_neon.h>
#endif

#define OI(o,j) ((j)==0?(o)->i0:(j)==1?(o)->i1:(j)==2?(o)->i2:(o)->i3)
#define OO(o,j) ((j)==0?(o)->o0:(j)==1?(o)->o1:(j)==2?(o)->o2:(o)->o3)
#define SHP(o,j) ((j)==0?(o)->sh0:(j)==1?(o)->sh1:(j)==2?(o)->sh2:(o)->sh3)
#define PM(o,j) ((j)==0?(o)->pm0:(j)==1?(o)->pm1:(j)==2?(o)->pm2:(o)->pm3)
#define ST(o,j) ((j)==0?(o)->st0:(j)==1?(o)->st1:(j)==2?(o)->st2:(o)->st3)
#define EN(o,j) ((j)==0?(o)->en0:(j)==1?(o)->en1:(j)==2?(o)->en2:(o)->en3)
#define AX(o,j) ((j)==0?(o)->ax0:(j)==1?(o)->ax1:(j)==2?(o)->ax2:(o)->ax3)

#include "af_conv_neon.c"
int g_limit = NOPS;
static float *A[NVALS];      /* activation arena */
static int8_t *Wq[NWM];      /* int8 weights for NEON conv */
static int SH[NVALS][4], ND[NVALS];
static float *W[NWM];        /* dequantized weights */
static long NU[NVALS];

static long numel(int v){ long n=1; for(int i=0;i<ND[v];i++) n*=SH[v][i]; return n; }
static void setsh(int v,int n,const int*s){ ND[v]=n; for(int i=0;i<n;i++)SH[v][i]=s[i]; NU[v]=numel(v); }

static void conv_shape(const YOp*o){
    int H=SH[o->i0][2], Wd=SH[o->i0][3];
    int k0=o->w2,k1=o->w3;
    int Ho=(H+o->p0+o->p2-k0)/o->s0+1, Wo=(Wd+o->p1+o->p3-k1)/o->s1+1;
    int s[4]={1,o->w0,Ho,Wo}; setsh(o->o0,4,s);
}
static void prop(void){
    int in[4]={1,3,320,320}; setsh(IN_ID,4,in);
    for(int w=0;w<NWM;w++){ int s[4]={WM[w].n,1,1,1}; /* weight shape from conv ws */ }
    for(int p=0;p<NOPS;p++){
        const YOp*o=&OPS[p];
        /* weight shape */
        if(o->t==0){ int ws[4]={o->w0,o->w1,o->w2,o->w3}; setsh(o->i1,4,ws); }
        switch(o->t){
        case 0: conv_shape(o); break;
        case 1: setsh(o->o0,ND[o->i0],SH[o->i0]); break;
        case 2: case 3: case 4: case 5: {
            int a=o->i0,b=o->i1; int n=ND[a]>ND[b]?ND[a]:ND[b]; int s[4];
            for(int i=0;i<n;i++){ int x= i<n-ND[a]?1:SH[a][i-(n-ND[a])]; int y= i<n-ND[b]?1:SH[b][i-(n-ND[b])]; s[i]=x>y?x:y; }
            setsh(o->o0,n,s); break; }
        case 6: { int n=ND[o->i0]; int s[4]; memcpy(s,SH[o->i0],sizeof s); int ax=o->axis; if(ax<0)ax+=n;
            int tot=0; for(int j=0;j<o->ni;j++) tot+=SH[OI(o,j)][ax]; s[ax]=tot; setsh(o->o0,n,s); break; }
        case 7: { int H=SH[o->i0][2],Wd=SH[o->i0][3]; int Ho=(H+o->p0+o->p2-o->k0)/o->s0+1; int Wo=(Wd+o->p1+o->p3-o->k1)/o->s1+1; int s[4]={SH[o->i0][0],SH[o->i0][1],Ho,Wo}; setsh(o->o0,4,s); break; }
        case 8: { int s[4]; memcpy(s,SH[o->i0],sizeof s); s[2]=(int)(s[2]*o->sc2); s[3]=(int)(s[3]*o->sc3); setsh(o->o0,4,s); break; }
        case 9: { int s[4]; int n=o->nshape; long tot=1; int neg=-1;
            for(int i=0;i<n;i++){ s[i]=SHP(o,i); if(s[i]==-1){neg=i;} else tot*=s[i]; }
            if(neg>=0) s[neg]=(int)(NU[o->i0]/tot);
            /* handle 0 = copy dim */ for(int i=0;i<n;i++) if(SHP(o,i)==0) s[i]=SH[o->i0][i];
            setsh(o->o0,n,s); break; }
        case 10: { int s[4]; for(int i=0;i<ND[o->i0];i++) s[i]=SH[o->i0][PM(o,i)]; setsh(o->o0,ND[o->i0],s); break; }
        case 11: { int n=ND[o->i0]; int ax=o->axis; if(ax<0)ax+=n; int per=SH[o->i0][ax]/o->no;
            for(int j=0;j<o->no;j++){ int s[4]; memcpy(s,SH[o->i0],sizeof s); s[ax]=per; setsh(OO(o,j),n,s);} break; }
        case 12: { int n=ND[o->i0]; int s[4]; memcpy(s,SH[o->i0],sizeof s);
            for(int k=0;k<o->nse;k++){ int ax=AX(o,k); if(ax<0)ax+=n; int st=ST(o,k),en=EN(o,k); if(en<0)en+=s[ax]; if(en>s[ax])en=s[ax]; s[ax]=en-st; }
            setsh(o->o0,n,s); break; }
        case 13: setsh(o->o0,ND[o->i0],SH[o->i0]); break;
        }
    }
}

static void conv(const YOp*o){
    int wi=-1; for(int i=0;i<NWM;i++) if(WM[i].v==o->i1){wi=i;break;}
    if(wi<0) return;
    const float*x=A[o->i0]; float*y=A[o->o0];
    int C=SH[o->i0][1],H=SH[o->i0][2],Wd=SH[o->i0][3];
    int K=o->w0,k=o->w2,Ho=SH[o->o0][2],Wo=SH[o->o0][3];
    const float*b=BIAS+o->boff;
    long nin=NU[o->i0], nout=NU[o->o0];
    /* dynamic per-tensor activation quant */
    float mx=0; for(long i=0;i<nin;i++){ float v=x[i]<0?-x[i]:x[i]; if(v>mx)mx=v; }
    float sx=mx>0?mx/127.0f:1.0f;
    int8_t*xq=(int8_t*)malloc(nin); for(long i=0;i<nin;i++){ int q=(int)(x[i]/sx+ (x[i]>=0?0.5f:-0.5f)); xq[i]=(int8_t)(q>127?127:q<-127?-127:q); }
    int32_t*acc=(int32_t*)malloc(nout*sizeof(int32_t));
    conv2d_s8(xq,Wq[wi],acc,C,H,Wd,K,k,o->s0,o->p0);
    for(int kk=0;kk<K;kk++){ float s=sx*WSC[WM[wi].soff+kk]; float bb=o->bn?b[kk]:0;
        for(long i=0;i<(long)Ho*Wo;i++) y[(long)kk*Ho*Wo+i]=acc[(long)kk*Ho*Wo+i]*s+bb; }
    free(xq); free(acc);
}
static void runop(const YOp*o){
    float*y=A[o->o0]; const float*a=A[o->i0];
    long n=NU[o->o0];
    switch(o->t){
    case 0: conv(o); break;
    case 1: for(long i=0;i<n;i++) y[i]=1/(1+expf(-a[i])); break;
    case 2: case 3: case 4: case 5: {
        const float*b=A[o->i1]; long na=NU[o->i0], nb=NU[o->i1];
        for(long i=0;i<n;i++){ float av= na==1?a[0]:a[i]; float bv= nb==1?b[0]:b[i%nb];
            y[i]= o->t==2?av*bv: o->t==3?av+bv: o->t==4?av-bv: av/bv; }
        break; }
    case 6: { int nd=ND[o->o0]; int ax=o->axis; if(ax<0)ax+=nd;
        long inner=1; for(int d=ax+1;d<nd;d++) inner*=SH[o->o0][d];
        long outer=1; for(int d=0;d<ax;d++) outer*=SH[o->o0][d];
        long offa=0;
        for(int j=0;j<o->ni;j++){ const float*src=A[OI(o,j)]; long sa=SH[OI(o,j)][ax];
            for(long ob=0;ob<outer;ob++) memcpy(y+(ob*SH[o->o0][ax]+offa)*inner, src+ob*sa*inner, sa*inner*sizeof(float));
            offa+=sa; }
        break; }
    case 7: { int C=SH[o->i0][1],H=SH[o->i0][2],Wd=SH[o->i0][3],Ho=SH[o->o0][2],Wo=SH[o->o0][3];
        for(int c=0;c<C;c++)for(int oy=0;oy<Ho;oy++)for(int ox=0;ox<Wo;ox++){
            float m=-1e30f;
            for(int ky=0;ky<o->k0;ky++)for(int kx=0;kx<o->k1;kx++){
                int iy=oy*o->s0+ky-o->p0,ix=ox*o->s1+kx-o->p1;
                if(iy<0||iy>=H||ix<0||ix>=Wd)continue;
                float v=a[((long)c*H+iy)*Wd+ix]; if(v>m)m=v;
            }
            y[((long)c*Ho+oy)*Wo+ox]=m;
        } break; }
    case 8: { int C=SH[o->i0][1],H=SH[o->i0][2],Wd=SH[o->i0][3],Ho=SH[o->o0][2],Wo=SH[o->o0][3];
        for(int c=0;c<C;c++)for(int oy=0;oy<Ho;oy++)for(int ox=0;ox<Wo;ox++){
            int iy=oy/(int)o->sc2, ix=ox/(int)o->sc3; if(iy>=H)iy=H-1; if(ix>=Wd)ix=Wd-1;
            y[((long)c*Ho+oy)*Wo+ox]=a[((long)c*H+iy)*Wd+ix];
        } break; }
    case 9: case 10: case 13: memcpy(y,a,n*sizeof(float)); if(o->t==10){ /* transpose */
            int n0=ND[o->i0]; long idx[4]={0,0,0,0};
            for(long i=0;i<n;i++){ long src=0; int rem[4]; long t=i;
                for(int d=0;d<n0;d++){ rem[d]=t/ (NU[o->o0]/1); }
                /* compute dst coords */ long co[4]; long tt=i;
                for(int d=0;d<n0;d++){ long stride=1; for(int e=d+1;e<n0;e++)stride*=SH[o->o0][e]; co[d]=tt/stride; tt%=stride; }
                long si=0; for(int d=0;d<n0;d++){ int sd=PM(o,d); long stride=1; for(int e=sd+1;e<n0;e++)stride*=SH[o->i0][e]; si+=co[d]*stride; }
                y[i]=a[si];
            }
        } if(o->t==13){ int nd=ND[o->i0]; int ax=o->axis; if(ax<0)ax+=nd;
            long L=SH[o->i0][ax]; long inner=1; for(int d=ax+1;d<nd;d++) inner*=SH[o->i0][d];
            long outer=n/(L*inner);
            for(long o_=0;o_<outer;o_++) for(long in=0;in<inner;in++){
                long base=o_*L*inner+in; float mx=-1e30f;
                for(long j=0;j<L;j++){ float v=a[base+j*inner]; if(v>mx)mx=v; }
                float s=0; for(long j=0;j<L;j++){ y[base+j*inner]=expf(a[base+j*inner]-mx); s+=y[base+j*inner]; }
                for(long j=0;j<L;j++) y[base+j*inner]/=s;
            }
        } break;
    case 11: { long off=0; for(int j=0;j<o->no;j++){ long m=NU[OO(o,j)]; memcpy(A[OO(o,j)],a+off,m*sizeof(float)); off+=m; } break; }
    case 12: { /* slice: copy subtensor */ int n0=ND[o->i0];
        long st[4]={0,0,0,0}; for(int k=0;k<o->nse;k++){int ax=AX(o,k); if(ax<0)ax+=n0; st[ax]=ST(o,k);}
        long co[4]={0,0,0,0};
        for(long i=0;i<n;i++){ long tt=i; long si=0;
            for(int d=0;d<n0;d++){ long stride=1; for(int e=d+1;e<n0;e++)stride*=SH[o->o0][e]; co[d]=tt/stride; tt%=stride; }
            for(int d=0;d<n0;d++){ long stride=1; for(int e=d+1;e<n0;e++)stride*=SH[o->i0][e]; si+=(co[d]+st[d])*stride; }
            y[i]=a[si];
        } break; }
    }
}

int yolo_init(const char* binpath){
    for(int v=0;v<NVALS;v++){
        if(SHP[v][0]>0){ int s[4]={SHP[v][1],SHP[v][2],SHP[v][3],SHP[v][4]}; setsh(v,SHP[v][0],s); }
    }
    for(int p=0;p<NOPS;p++) if(OPS[p].t==0){ int ws[4]={OPS[p].w0,OPS[p].w1,OPS[p].w2,OPS[p].w3}; setsh(OPS[p].i1,4,ws); }
    for(int v=0;v<NVALS;v++){ if(NU[v]>0){ A[v]=(float*)malloc(NU[v]*sizeof(float)); } }
    for(int i=0;i<NCM;i++){ int v=CM[i][0]; if(A[v]) memcpy(A[v], CD+CM[i][1], CM[i][2]*sizeof(float)); }
    FILE*f=fopen(binpath,"rb"); if(!f) return -1;
    for(int i=0;i<NWM;i++){
        long n=WM[i].n;
        for(int p=0;p<NOPS;p++) if(OPS[p].t==0 && OPS[p].i1==WM[i].v){ n=(long)OPS[p].w0*OPS[p].w1*OPS[p].w2*OPS[p].w3; break; }
        W[i]=(float*)malloc(n*sizeof(float));
        signed char*q=(signed char*)malloc(n); fread(q,1,n,f);
        long kk=1; long C=1; for(int p=0;p<NOPS;p++) if(OPS[p].t==0&&OPS[p].i1==WM[i].v){ kk=(long)OPS[p].w2*OPS[p].w3; C=OPS[p].w1; break; }
        for(long j=0;j<n;j++){ int co=(int)(j/(C*kk)); W[i][j]=((float)q[j]-WZP[WM[i].zoff+co])*WSC[WM[i].soff+co]; }
        Wq[i]=(int8_t*)malloc(n); memcpy(Wq[i],q,n);
        free(q);
    }
    fclose(f);
    return 0;
}
const float* yolo_run(const float*img){
    memcpy(A[IN_ID],img,NU[IN_ID]*sizeof(float));
    for(int p=0;p<g_limit && p<NOPS;p++){
#ifndef __ARM_NEON
        fprintf(stderr,"op%d t%d i0=%d o0=%d NUo=%ld\n",p,OPS[p].t,OPS[p].i0,OPS[p].o0,NU[OPS[p].o0]); fflush(stderr);
#endif
        runop(&OPS[p]); }
    return A[OUT_ID];
}
