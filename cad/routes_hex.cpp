// Small orthogonal/diagonal maze router for the central radio area, 0.1 mm grid.
#include <iostream>
#include <map>
#include <vector>
#include <cmath>
#include <queue>
#include <algorithm>
#include <set>
using namespace std;
constexpr int W=521,H=641,A=W*H,N=A*3;
int obs[N],via[A],cost[N],prevcell[N],goal[N];
map<string,int> ids;set<int> escapes;int lastvia;
map<int,set<int>> pads;
int cell(double x,double y,int layer=0){return lround(x*10)+260+W*(lround(y*10)+320)+layer*A;}
double X(int i){return (i%W-260)*.1;}
double Y(int i){return ((i%A)/W-320)*.1;}
void mark(int& v,int id){if(v==0||v==id)v=id;else v=-1;}
void block(int id,double x,double y,double w,double h,int l,bool pad=false){
 for(int i=max(0,int(260+(x-w/2-1)*10));i<=min(W-1,int(261+(x+w/2+1)*10));i++)
 for(int j=max(0,int(320+(y-h/2-1)*10));j<=min(H-1,int(321+(y+h/2+1)*10));j++){
    int p=i+j*W;
    double d=hypot(max(0.,abs(X(p)-x)-w/2),max(0.,abs(Y(p)-y)-h/2));
    if(d<.237) for(int a=0;a<3;a++)if(l==a||l<0)mark(obs[p+a*A],id);
    if(d<.411)mark(via[p],pad?-1:id);
 }
}
void placevia(int p,int id){
 lastvia=p%A;escapes.insert(lastvia);cout<<id<<" -1 "<<X(p)<<" "<<Y(p)<<" 0 0\n";
 block(id,X(p),Y(p),.5,.5,-1,true);
}
bool route(int id,set<int>&todo,set<int>&tree,bool ground){
 static const int dirs[]={1,-1,W,-W,W-1,1-W,W+1,-1-W};
 priority_queue<pair<int,int>> q;
 fill(cost,cost+N,100000000);
 fill(goal,goal+N,0);
 for(auto i:tree)goal[i]=1;
 for(auto i:todo){cost[i]=0;prevcell[i]=-1;q.push({0,i});}
 int p=-1;
 while(!q.empty()){
   auto [d,u]=q.top();q.pop();
   if(-d!=cost[u])continue;
   if(goal[u]||(ground&&via[u%A]==0)){p=u;break;}
   auto visit=[&](int v,int delta){
     if(v<0||v>=N||(obs[v]&&obs[v]!=id))return;
     int c=delta-d;
     if(c<cost[v]){cost[v]=c;prevcell[v]=u;q.push({-c,v});}
   };
   for(int a:dirs)visit(u+a,((abs(a)==1||abs(a)==W)?10:14)+(prevcell[u]>=0&&u-prevcell[u]!=a?9:0)+(u>=2*A?2:0));
   if(!ground && (!via[u%A]||(escapes.count(u%A)&&obs[u]==id))) for(int i=0;i<3;i++)visit(u%A+i*A,190);
 }
 if(p<0)return false;
 if(ground&&!goal[p])placevia(p,id);
 int end=p;
 while(true){
   tree.insert(p);
   int n=prevcell[p];
   if(n<0){todo.erase(p);break;}
   if(abs(n-p)>=A){
      if(!escapes.count(p%A))placevia(p,id);
      for(int l=0;l<3;l++)tree.insert(p%A+l*A);
      end=n;
   }else{
      block(id,X(p),Y(p),.15,.15,p/A);
      if(prevcell[n]-n!=n-p||prevcell[n]<0){
        cout<<id<<" "<<p/A<<" "<<X(end)<<" "<<Y(end)<<" "<<X(n)<<" "<<Y(n)<<"\n";
        end=n;
      }
   }
   p=n;
 }
 return true;
}
int main(int argc, char **argv){
 if(argc!=6)return 2;
 const double exclusion=stod(argv[1])*.5+.55;
 const double hexAF=stod(argv[3]), notchStart=stod(argv[4]), notchHalf=stod(argv[5]);
 const double hexHalf=hexAF*.5, hexCirc=hexAF/sqrt(3.0);
 int id,l,s;double x,y,w,h;string name;
 while(cin>>id>>name>>x>>y>>w>>h>>l>>s){
    ids[name]=id;
    block(id,x,y,w,h,l,s!=0);
    if(s==1){
        pads[id].insert(cell(x,y));
        // Reserve escape corridors out of fine pitch parts
        if(abs(x+8)<2.6 && abs(y)<2.6){
            if(w>h)block(id,x+(x>-8?.69:-.69),y,.7,.15,0);
            else if(int(round((x+10.25)*2))%2)block(id,x,y+(y>0?.51:-.51),.15,.34,0);else block(id,x,y+(y>0?.95:-.95),.15,1.22,0);
        }
        if(x>.9&&x<1&&abs(y)<.5)block(id,1.37,y,.53,.15,0);
    }
 }
 for(int p=0;p<A;p++){
   x=X(p);y=Y(p);
   bool inside=(fabs(x)<=hexHalf)&&(fabs(y)<=hexCirc-fabs(x)/sqrt(3.0));
   bool notch=(x>notchStart)&&(fabs(y)<notchHalf);
   if(!inside||notch){
     for(int l=0;l<3;l++)obs[p+l*A]=-1;
     via[p]=-1;
   }
   if(hypot(x,abs(y)-stod(argv[2])/2)<exclusion){
     obs[p+A]=obs[p+2*A]=-1;via[p]=-1;
   }
 }
 vector<string> order={"GND","V2","V3","V1","XP","XN","DM","DP","D+","D-","CC1","VBUS","3V3","SEL1","IO2","EN","SEL2","SEL3"};
 for(auto it:ids)if(find(order.begin(),order.end(),it.first)==order.end())order.push_back(it.first);
 for(auto &entry:pads){
    id=entry.first;
    if(id==ids["GND"]||entry.second.size()<=1)continue;
    auto tmp=entry.second;
    for(int u:tmp){
        x=X(u);y=Y(u);
        if(abs(x+8)<=1.85 && abs(abs(y)-2.4)<.05){
            double yy=(y<0?-1:1)*(int(round((x+10.25)*2))%2?3.4:4.2);
            int v=cell(x,yy);
            if(via[v]&&via[v]!=id)continue;
            placevia(v,id);
            cout<<id<<" 0 "<<x<<" "<<y<<" "<<x<<" "<<yy<<"\n";
            block(id,x,(y+yy)/2,.15,abs(yy-y)+.15,0);
            entry.second.erase(u);entry.second.insert(v+A);
        }
    }
 }
 for(auto &entry:pads){
    id=entry.first;
    if(id==ids["GND"]||entry.second.size()==1)continue;
    auto tmp=entry.second;
    for(int u:tmp){
        x=X(u);y=Y(u);
        if(u>=A)continue;
        if((abs(x+8)<=2.65&&abs(y)<2.65)||(x>.9&&x<1.1&&abs(y)<.5)||(x==5.6&&abs(y)<2)){
            set<int> single={u},none;
            if(route(id,single,none,true)){
                entry.second.erase(u);entry.second.insert(lastvia+A);
            }else cerr<<"escape fail "<<id<<" "<<x<<" "<<y<<"\n";
        }
    }
 }
 for(auto name:order){
   id=ids[name];auto todo=pads[id];if(todo.empty())continue;
   set<int> tree;
   bool g=name=="GND";
   if(!g){tree.insert(*todo.begin());todo.erase(todo.begin());}
   while(!todo.empty()&&route(id,todo,tree,g)){}
   for(int p:todo)cerr<<"blocked "<<name<<" "<<X(p)<<" "<<Y(p)<<"\n";
 }
}
