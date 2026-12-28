% Run inside low/ or high/ after openEMS geometry.xml
addpath('/opt/homebrew/share/openEMS/matlab','/opt/homebrew/share/CSXCAD/matlab');
load('meta.mat');
ff=CalcNF2FF(nf,pwd,f,(0:3:180)*pi/180,(0:3:360)*pi/180,'Center',[0 0 0]);
