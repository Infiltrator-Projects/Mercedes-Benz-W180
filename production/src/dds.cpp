#include<bits/stdc++.h>
using namespace std;
using B=unsigned char;
struct P{int r,g,b;P operator+(P a)const{return {r+a.r,g+a.g,b+a.b};}P operator-(P a)const{return {r-a.r,g-a.g,b-a.b};}P operator*(int k)const{return {r*k,g*k,b*k};}P operator/(int k)const{return {r/k,g/k,b/k};} int dot(P a)const{return r*a.r+g*a.g+b*a.b;}int rgb()const{return ((r*31+127)/255)*2048+((g*63+127)/255)*32+(b*31+127)/255;}};
P expand(int a){return {(a>>11)*255/31,((a>>5)&63)*255/63,(a&31)*255/31};}
struct Block{uint16_t a,b;unsigned idx;};
Block bc(P *col){
 P mean{},minx{255,255,255},maxx{};
 for(int i=0;i<16;i++){P p=col[i];mean=mean+p;minx={min(minx.r,p.r),min(minx.g,p.g),min(minx.b,p.b)};maxx={max(maxx.r,p.r),max(maxx.g,p.g),max(maxx.b,p.b)};}
 mean=mean/16;P axis=maxx-minx,seed=axis;
 for(int k=0;k<2;k++){
  P v{};for(int i=0;i<16;i++){P p=col[i]-mean;v=v+p*p.dot(axis);}
  axis=v/max(1,max({abs(v.r),abs(v.g),abs(v.b)})/255);if(!axis.dot(axis))axis=seed;
 }
 int lo=INT_MAX,hi=INT_MIN;int a=0,b=0;
 for(int i=0;i<16;i++){int d=col[i].dot(axis);if(d<lo){lo=d;a=col[i].rgb();} if(d>hi){hi=d;b=col[i].rgb();}}
 if(a<b)swap(a,b);
 if(a==b){if(!a)a++;else b--;}
 P colors[]={expand(a),expand(b),(expand(a)*2+expand(b))/3,(expand(a)+expand(b)*2)/3};
 unsigned idx=0;
 for(int i=0;i<16;i++){
  int dist=INT_MAX,q=0;for(int j=0;j<4;j++){P d=col[i]-colors[j];int err=d.dot(d)+d.g*d.g;if(err<dist){dist=err;q=j;}}
  idx|=(unsigned)q<<(i*2);
 }
 return {(uint16_t)a,(uint16_t)b,idx};
}
int main(int ac,char**av){
 int sz=atoi(av[1]),n=atoi(av[2]),c=atoi(av[3]),scale=sz/n;
 vector<B> raw(c*sz*sz);if(!ifstream(av[4],ios::binary).read((char*)raw.data(),raw.size()))return 1;
 ofstream out(av[5],ios::binary);unsigned h[32]={0x20534444,124,0xa1007u,(unsigned)n,(unsigned)n,(unsigned)n*n/2,0,(unsigned)log2(n)+1};
 h[19]=32;h[20]=4;h[21]=0x31545844;h[27]=0x401008;out.write((char*)h,128);
 vector<P> next(n*n);
 for(int y=0;y<n;y++)for(int x=0;x<n;x++){
  P p{};for(int a=0;a<scale;a++)for(int b=0;b<scale;b++){B* v=&raw[((y*scale+a)*sz+x*scale+b)*c];p=p+(c==3?P{v[0],v[1],v[2]}:P{v[0],v[0],v[0]});}
  next[y*n+x]=p/(scale*scale);
 }
 for(;n;n/=2){
  for(int y=0;y<n;y+=4)for(int x=0;x<n;x+=4){P q[16];for(int a=0;a<16;a++)q[a]=next[min(n-1,y+a/4)*n+min(n-1,x+a%4)];auto b=bc(q);out.write((char*)&b,8);}
  for(int i=0;i<n/2;i++)for(int j=0;j<n/2;j++){
   P*q=&next[i*n*2+2*j];next[i*n/2+j]=(q[0]+q[1]+q[n]+q[n+1])/4;
  }
 }
 return !out.good();
}
