// Units in mm. Ray integral for complex material contrast and matrix-free SART.
#include <math.h>
#include <stdint.h>
void trace(int n, double *nodes, uint8_t *vol, double *coef, float *dest){
    int m=0;
    for(int i=0;i<n;i++)for(int j=i+1;j<n;j++,m++){
        double *a=nodes+3*i,*b=nodes+3*j;
        double x=b[0]-a[0], y=b[1]-a[1], z=b[2]-a[2];
        double d=sqrt(x*x+y*y+z*z);
        int steps=ceil(d/2.0);
        double s[6]={0};
        for(int t=0;t<steps;t++){
            double f=(t+.5)/steps;
            int iy=(int)((a[1]+y*f)*.4+80.5);
            if((unsigned)iy>160)continue;
            int ix=(int)((a[0]+x*f)*.4+216.5);
            if((unsigned)ix>432)continue;
            int iz=(int)((a[2]+z*f)*.4+360.5);
            int k=vol[(iz*161+iy)*433+ix];
            if(k==5)continue;
            for(int l=0;l<6;l++)s[l]+=coef[6*k+l];
        }
        for(int l=0;l<6;l++)dest[6*m+l]=s[l]*d/steps;
    }
}
// 57 x 35 x 91 volume at 20 mm pitch
void update(int n, double *nodes,float *data,float *img,float *base,float *out,int iter,int skip){
    int m=0;
    for(int i=0;i<n;i++)for(int j=i+1;j<n;j++,m++){
        if(skip && ((i%2)||(j%2)))continue;
        double *a=nodes+3*i,*b=nodes+3*j;
        double x=b[0]-a[0], y=b[1]-a[1], z=b[2]-a[2];
        double d=sqrt(x*x+y*y+z*z);
        int steps=ceil(d/16.),ids[180],count=0;
        float v=0;
        for(int t=0;t<steps;t++){
            double f=(t+.5)/steps;
            int iy=(int)floor((a[1]+y*f)*.05+17.5);
            if((unsigned)iy>34)continue;
            int ix=(int)floor((a[0]+x*f)*.05+28.5);
            if((unsigned)ix>56)continue;
            int iz=(int)floor((a[2]+z*f)*.05+45.5);
            int k=(iz*35+iy)*57+ix;
            ids[count++]=k;v+=img[k];
        }
        if(!count)continue;
        float err=(data[m]*steps/d-v)/count;
        if(data[m]>=5.99 && err<0)err=0;
        for(int t=0;t<count;t++){
            int id=ids[t];
            out[id]+=err;
            if(!iter)base[id]+=1;
        }
    }
}
