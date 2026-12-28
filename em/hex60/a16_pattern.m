% Octave equivalent for a local openEMS installation. Run in an empty folder.
addpath('/opt/homebrew/share/openEMS/matlab','/opt/homebrew/share/CSXCAD/matlab');
hex = @(a) a*[.5 0 -.5 -.5 0 .5; [1 2 1 -1 -2 -1]/sqrt(12)];
mesh.x=SmoothMeshLines([-80 -35:35 80],3,1.45);
mesh.y=mesh.x;
mesh.z=SmoothMeshLines([-54 -1.6 -1.2906 -.65 0 5 5.4 5.8 13.935 14.335 14.735 69],3,1.45);
for tx=[1 3]
  if tx==1; f=2.44e9; folder='low'; else; f=5.8e9; folder='high'; end
  mkdir(folder);
  F=InitFDTD('NrTS',25000,'EndCriteria',1e-4);
  F=SetGaussExcite(F,f,1.3e9);
  F=SetBoundaryCond(F,repmat({'PML_8'},1,6));
  C=DefineRectGrid(InitCSX(),.001,mesh);
  C=AddMetal(C,'PEC');
  C=AddMaterial(C,'FR4');
  C=SetMaterialProperty(C,'FR4','Epsilon',4.3,'Kappa',2*pi*f*8.854e-12*4.3*.018);
  C=AddLinPoly(C,'FR4',1,2,-1.6,hex(60),1.6);
  C=AddPolygon(C,'PEC',3,2,-1.2906,hex(58.8));
  C=AddPolygon(C,'PEC',3,2,0,hex(13));
  for i=1:6
    j=[i mod(i,6)+1];
    trap=@(a,b) [hex(a)(:,j) hex(b)(:,fliplr(j))];
    C=AddPolygon(C,'PEC',3,2,0,trap(44,17));
    for z=[5 13.935]
      C=AddLinPoly(C,'FR4',1,2,z,trap(60,22),.8);
      C=AddPolygon(C,'PEC',3,2,z+.8,trap(42,22));
    end
  end
  xy=[16 0;0 16;3 0;0 3];
  for k=1:4
    if k<=2; a=0;b=5.8;else; a=-1.2906;b=0;end
    [C,p{k}]=AddLumpedPort(C,5,k,50,[xy(k,:) a],[xy(k,:) b],[0 0 1],k==tx);
  end
  [C,nf]=CreateNF2FFBox(C,'nf',[mesh.x(10) mesh.y(10) mesh.z(10)], ...
        [mesh.x(end-9) mesh.y(end-9) mesh.z(end-9)],'Frequency',f);
  WriteOpenEMS([folder '/geometry.xml'],F,C);
  save('-binary',[folder '/meta.mat'],'nf','f','p','tx');
end
