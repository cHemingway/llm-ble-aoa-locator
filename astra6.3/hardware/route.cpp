// Local two-layer routing within the corridor between patch rows.
// Distances in 0.1 mm. layer 1 = In2.
#include <cmath>
#include <cstdio>
#include <algorithm>
#include <queue>
#include <vector>
using namespace std;
const int S=1600,M=2560000;
static int cost[M*2],from[M*2];
static bool mask[M*2],novia[M],target[M*2];
extern "C" int route(double* obstacles,int count,int net,double width,int start,int* ends,int nend,int* result,int isgnd,int mode){
 fill(mask,mask+M*2,false);fill(novia,novia+M,false);fill(target,target+M*2,false);fill(cost,cost+M*2,1e8);
 for(int i=0;i<nend;i++)target[ends[i]]=true;
 for(int i=0;i<count;i++){
  auto q=obstacles+8*i;int id=q[0],l=q[1];double x=q[2]*10,y=q[3]*10,a=q[4]*5,b=q[5]*5,r=q[6]*10;
  for(int j=max(0,int(y-b-r-7));j<=min(1599,int(y+b+r+7));j++)for(int k=max(0,int(x-a-r-7));k<=min(1599,int(x+a+r+7));k++){
   int t=j*S+k;
   double d=hypot(max(0.,abs(x-k)-a),max(0.,abs(y-j)-b))-r;
   if(d<(id==net?(q[7]?3.4:0):4.35))novia[t]=true;
   if(id!=net && d<width*5+1.58){if(l!=1)mask[t]=1;if(l!=0)mask[t+M]=1;}
  }
 }
 using P=pair<int,int>;priority_queue<P,vector<P>,greater<P>> Q;
 Q.push({0,start});cost[start]=0;from[start]=-1;
 int dx[]={1,-1,S,-S,S+1,S-1,1-S,-1-S};
 while(!Q.empty()){
  auto [c,t]=Q.top();Q.pop();if(cost[t]!=c)continue;
  int v=t%M,x=v%S,y=v/S;
  if(!((x>=480&&x<=1080&&y>=420&&y<=1130)||(x>=478&&x<=596&&y>=7&&y<440)))continue;
  bool change=!novia[v];
  if(target[t]||(isgnd&&change)){
   int n=0;for(int w=t;w!=-1;w=from[w])result[n++]=w;return n;
  }
  for(int j=0;j<9;j++){
   if(j==8&&(!change||mode==1))continue;
   int u=j==8?(t<M?t+M:t-M):t+dx[j];
   if(mask[u])continue;
   int k=c+(j==8?400:j>=4?14:10)+(from[t]!=-1&&u-t!=t-from[t]?22:0)+(u>=M?mode:0);
   if(cost[u]>k){cost[u]=k;from[u]=t;Q.push({k,u});}
  }
 }
 return 0;
}
