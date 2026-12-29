// Three-dimensional Maxwell solver. Fields use E and Z0 H. Standard cubic Yee grid.
// Convolutional absorber, kappa=1, alpha=0. Transverse derivative memory only in border slabs.
#include <math.h>
#include <stdlib.h>
#include <dispatch/dispatch.h>
#include <stdio.h>
#define W 4
typedef struct {
 int nx,ny,nz,n,P,ef;
 float c,*f[6],*a,*b,*psi[12],*decay[6];
} Grid;
static void step(void *context,size_t task){
 Grid *g=context;int nx=g->nx,ny=g->ny,nz=g->nz,n=g->n,P=g->P;
 int dims[3]={nx,ny,nz},stride[3]={1,nx,nx*ny};
 int z0=1+(nz-2)*task/W,z1=1+(nz-2)*(task+1)/W;
 int ef=g->ef,off=ef?0:3,src=3-off;
 float c=g->c;
 float *restrict A=g->a,*restrict B=g->b;
 for(int t=0;t<3;t++){
    int j=(t+1)%3,k=(t+2)%3,sj=stride[j],sk=stride[k];
    float *restrict v=g->f[off+t],*restrict u=g->f[src+k],*restrict w=g->f[src+j];
    for(int z=z0;z<z1;z++)for(int y=1;y<ny-1;y++){
       int i0=z*nx*ny+y*nx;
       if(ef){
        for(int i=i0+1;i<i0+nx-1;i++)v[i]=A[i]*v[i]+B[i]*((u[i]-u[i-sj])-(w[i]-w[i-sk]));
       }else{
        for(int i=i0+1;i<i0+nx-1;i++)v[i]+=c*((u[i]-u[i+sj])-(w[i]-w[i+sk]));
       }
    }
    for(int q=0;q<2;q++){
      int ax=q?k:j,st=stride[ax]*(ef?-1:1);
      float *restrict mem=g->psi[2*(off+t)+q],*restrict b=g->decay[3*ef+ax];
      float *d=q?w:u;float sign=q?-1:1;
      for(int z=z0;z<z1;z++){
       if(ax==2 && z>P && z<nz-P-1)continue;
       for(int y=1;y<ny-1;y++){
        if(ax==1 && y>P && y<ny-P-1)continue;
        int i0=z*nx*ny+y*nx;
        int stop=(ax==0?P+1:nx-1);
        for(int part=0;part<=(ax==0);part++){
         int start=part?nx-P-1:1;
         if(part)stop=nx-1;
         for(int x=start;x<stop;x++){
          int i=i0+x;
          float l=b[ax==0?x:ax==1?y:z];
          float v1=mem[i]*l+(l-1)*(d[i]-d[i+st]);
          mem[i]=v1;v[i]+=sign*(ef?B[i]:c)*v1;
         }
        }
       }
      }
    }
 }
}
void run(int nx,int ny,int nz,int P,float c,int nt,float *a,float *b,int ns,int *sid,float *pulse,int nr,int *rid,float *trace,int nobs,int *obs,float *weight,float *field){
 Grid grid={.nx=nx,.ny=ny,.nz=nz,.n=nx*ny*nz,.P=P,.c=c,.a=a,.b=b};
 int n=grid.n;int dims[]={nx,ny,nz};
 for(int j=0;j<12;j++)grid.psi[j]=calloc(n,4);
 for(int j=0;j<6;j++){
  grid.f[j]=calloc(n,4);
  int m=dims[j%3];float *d=grid.decay[j]=calloc(m,4);
  for(int i=0;i<m;i++){
   float x=i+(j<3?.5f:0.f);
   float t=fmaxf(0,(P+.5f-fminf(x,m-1-x))/P);
   d[i]=expf(-c*3.3f*t*t*t);
  }
 }
 dispatch_queue_t queue=dispatch_get_global_queue(DISPATCH_QUEUE_PRIORITY_DEFAULT,0);
 for(int s=0;s<nt;s++){
  for(int ef=0;ef<2;ef++){
   grid.ef=ef;
   dispatch_apply_f(W,queue,&grid,step);
  }
  for(int j=0;j<ns;j++){int idx=sid[j];grid.f[2][idx]+=b[idx]*pulse[s*ns+j];}
  for(int j=0;j<nr;j++)trace[s*nr+j]=grid.f[2][rid[j]];
  if(s%3==0)for(int j=0;j<nobs;j++){
    int i=obs[j];
    for(int d=0;d<3;d++){
     float v=grid.f[d][i];
     field[(d*2)*nobs+j]+=v*weight[2*s];
     field[(d*2+1)*nobs+j]+=v*weight[2*s+1];
    }
  }
 }
 for(int j=0;j<12;j++)free(grid.psi[j]);
 for(int j=0;j<6;j++){free(grid.f[j]);free(grid.decay[j]);}
}
