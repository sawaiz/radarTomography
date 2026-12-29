// One work item per C3 ADC sample. Each record has its own path coefficients.
float2 cmul(float2 a, float2 b) {
    return (float2)(a.x*b.x-a.y*b.y,a.x*b.y+a.y*b.x);
}
uint scramble(uint x) {
    x ^= x >> 16; x *= 0x7feb352du;
    x ^= x >> 15; x *= 0x846ca68bu;
    return x ^ (x >> 16);
}
float2 phasor(float angle) { return (float2)(cos(angle),sin(angle)); }
__kernel void synth(__global const float2 *pulse, __global const float4 *paths,
                    __global const float4 *clockdata, __global uint *words,
                    int rate, int npath, uint seed) {
    const uint k=get_global_id(0), row=k/16380, n=k%16380;
    // clockdata = LTF start (us), sample error (ppm), CFO (Hz), initial phase (rad)
    float4 c=clockdata[row];
    float t=(float)n/((float)rate*(1.0f+1e-6f*c.y))-c.x;
    float2 z=(float2)(0.0f);
    if (t>=-9.0f && t<42.5f) {
        for (int j=0;j<npath;++j) {
            float4 p=paths[row*npath+j];
            float q=(t+9.0f-p.z)*400.0f;
            int u=(int)floor(q);
            if (u>=0 && u<20399) {
                float2 v=mix(pulse[u],pulse[u+1],q-(float)u);
                z+=cmul(v,p.xy);
            }
        }
    }
    z=cmul(z,phasor(c.w+6.283185307f*1e-6f*c.z*t));
    // Gaussian ADC noise and a weak persistent in-band interferer.
    float a=((float)(scramble(seed+2*k)>>8)+0.5f)*5.96046448e-8f;
    float b=(float)(scramble(seed+2*k+1)>>8)*5.96046448e-8f;
    z+=3.5f*sqrt(-2.0f*log(a))*phasor(6.283185307f*b);
    z+=1.8f*phasor(6.283185307f*1.35f*t+c.w);
    int2 adc=convert_int2_rte(clamp(z,-512.0f,511.0f));
    words[k]=((uint)adc.x&1023u)|(((uint)(-adc.y)&1023u)<<10)|(42u<<20);
}
