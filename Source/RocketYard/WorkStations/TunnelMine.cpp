#include "WorkStations/TunnelMine.h"
#include "AI_And_Events/MineCreature.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RocketYardTypes.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/ItemPickupActor.h"
#include "Tactile/RYTactileFX.h"
#include "WorkStations/RYRockChips.h"
#include "WorkStations/RYWorkCoopSubsystem.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/GameStateBase.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "ProceduralMeshComponent.h"
#include "Sound/SoundBase.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	// Shape of the floor (cm). The rock grid has a 30 cm step, so every size here is a multiple of it where chunks meet.
	constexpr float TunnelStep = 30.f;
	constexpr float GalleryHalfLength = 2600.f;
	constexpr float GalleryHalfWidth = 250.f;
	constexpr float GalleryHeight = 340.f;
	constexpr float HallHalfX = 480.f;
	constexpr float HallHalfY = 430.f;
	constexpr float HallHeight = 430.f;
	constexpr float TunnelHalfWidth = 160.f;
	constexpr float TunnelHeight = 300.f;
	constexpr float SliceCm = 300.f;
	/** V where the mouth of a tunnel (slice 0) begins: the gallery's wall */
	constexpr float MouthV = GalleryHalfWidth;
	/** Rock nearer to the gallery's axis than this belongs to the gallery's chunks, the rest to the tunnels' */
	constexpr int32 GallerySideCells = 16;
	constexpr int32 GalleryChunkCells = 20;
	constexpr int32 NumGalleryChunks = 9;
	constexpr int32 TunnelSideCells = 7;
	constexpr int32 TunnelChunkCells = 10;
	constexpr int32 NumTunnelChunks = ATunnelMine::MaxSlices + 1;
	constexpr int32 BottomCell = -1;
	constexpr int32 TopCell = 16;

	constexpr float TunnelXs[ATunnelMine::NumTunnels] = { -1710.f, -810.f, 1290.f, -1200.f, 1500.f };
	constexpr float TunnelSides[ATunnelMine::NumTunnels] = { 1.f, 1.f, 1.f, -1.f, -1.f };
	constexpr float GalleryFrames[] = { -2400.f, -1980.f, -1455.f, -1005.f, -600.f, 600.f, 1000.f, 1770.f, 2250.f };

	constexpr uint8 AllPieces = 7;

	/** Two octaves of cheap waves, 0..1 */
	float Waves(const FVector& P, float Size)
	{
		const FVector Q = P / Size;
		const float A = FMath::Sin(Q.X * 1.3f + Q.Y * 0.8f + 1.7f * FMath::Sin(Q.Z * 0.9f)) + FMath::Cos(Q.Y * 1.1f - Q.Z * 1.4f + 0.6f);
		const float B = FMath::Sin(Q.X * 2.9f - Q.Z * 2.3f + 2.f) + FMath::Cos(Q.Y * 3.1f + Q.X * 1.7f);
		return FMath::Clamp(0.5f + 0.18f * A + 0.08f * B, 0.f, 1.f);
	}

	/** Distance to a passage with rounded upper corners; < 0 inside. Side = distance from its axis. */
	float Passage(float Side, float Z, float HalfWidth, float Height, float Corner)
	{
		const float QX = Side - (HalfWidth - Corner);
		const float QZ = Z - (Height - Corner);
		return FMath::Sqrt(FMath::Square(FMath::Max(QX, 0.f)) + FMath::Square(FMath::Max(QZ, 0.f))) + FMath::Min(FMath::Max(QX, QZ), 0.f) - Corner;
	}

	/** The rock grid's corners of one cell and its split into six tetrahedra round the same diagonal */
	const FIntVector Corners[8] = { {0,0,0}, {1,0,0}, {1,1,0}, {0,1,0}, {0,0,1}, {1,0,1}, {1,1,1}, {0,1,1} };
	const int32 TunnelTets[6][4] = { {0,5,1,6}, {0,1,2,6}, {0,2,3,6}, {0,3,7,6}, {0,7,4,6}, {0,4,5,6} };

	UInstancedStaticMeshComponent* MakeInstances(AActor* Owner, USceneComponent* Root, const TCHAR* Name, UStaticMesh* Mesh)
	{
		UInstancedStaticMeshComponent* C = Owner->CreateDefaultSubobject<UInstancedStaticMeshComponent>(Name);
		C->SetupAttachment(Root);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetStaticMesh(Mesh);
		return C;
	}

	void TellPlayer(const ACH_Prisoner* Prisoner, const FString& Text, ENotifySeverity Severity)
	{
		if (APC_PrisonerController* PC = Prisoner ? Cast<APC_PrisonerController>(Prisoner->GetController()) : nullptr)
		{
			PC->Client_ShowStatusMessage(FText::FromString(Text), Severity);
		}
	}
}

ATunnelMine::ATunnelMine()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	PrimaryActorTick.bCanEverTick = true;

	RootScene = CreateDefaultSubobject<USceneComponent>(TEXT("RootScene"));
	RootComponent = RootScene;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> PostAsset(TEXT("/Game/Art/MineElevator/SM_MineTimber_Post.SM_MineTimber_Post"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> BeamAsset(TEXT("/Game/Art/MineElevator/SM_MineTimber_Beam.SM_MineTimber_Beam"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> LampAsset(TEXT("/Game/Art/MineElevator/SM_MineTimber_Lamp.SM_MineTimber_Lamp"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> OreAsset(TEXT("/Game/Art/MineElevator/SM_MineOreNode_Iron.SM_MineOreNode_Iron"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CageAsset(TEXT("/Game/Art/MineElevator/SM_MineElevator_Cage.SM_MineElevator_Cage"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> RockAsset(TEXT("/Game/Art/MineElevator/M_MineSoil_PBR.M_MineSoil_PBR"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> GhostAsset(TEXT("/Game/Art/MineElevator/M_Shaft_GhostPreview.M_Shaft_GhostPreview"));
	static ConstructorHelpers::FObjectFinder<USoundBase> PickAsset(TEXT("/Game/Audio/Environment/SC_Mine_PickHit.SC_Mine_PickHit"));
	static ConstructorHelpers::FObjectFinder<USoundBase> BreakAsset(TEXT("/Game/Audio/Environment/SC_Mine_RockBreak.SC_Mine_RockBreak"));
	static ConstructorHelpers::FObjectFinder<USoundBase> HammerAsset(TEXT("/Game/Audio/Environment/SFX_Mine_TimberHammer.SFX_Mine_TimberHammer"));
	static ConstructorHelpers::FObjectFinder<USoundBase> BellAsset(TEXT("/Game/Audio/Environment/SFX_Mine_ElevatorBell.SFX_Mine_ElevatorBell"));
	static ConstructorHelpers::FObjectFinder<UDataTable> TableAsset(TEXT("/Game/Data/DT_TunnelMine.DT_TunnelMine"));
	RockMaterial = RockAsset.Object;
	PickSound = PickAsset.Object;
	BreakSound = BreakAsset.Object;
	HammerSound = HammerAsset.Object;
	BellSound = BellAsset.Object;
	SettingsTable = TableAsset.Object;

	CageMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("CageMesh"));
	CageMesh->SetupAttachment(RootScene);
	CageMesh->SetStaticMesh(CageAsset.Object);
	CageMesh->SetRelativeLocation(FVector(0.f, 0.f, -10.f));
	CageMesh->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));
	CageMesh->SetCollisionProfileName(TEXT("BlockAll"));

	Posts = MakeInstances(this, RootScene, TEXT("Posts"), PostAsset.Object);
	Beams = MakeInstances(this, RootScene, TEXT("Beams"), BeamAsset.Object);
	Lamps = MakeInstances(this, RootScene, TEXT("Lamps"), LampAsset.Object);
	Lamps->SetCastShadow(false);
	OreLumps = MakeInstances(this, RootScene, TEXT("OreLumps"), OreAsset.Object);

	for (int32 T = 0; T < NumTunnels; ++T)
	{
		for (int32 Piece = 0; Piece < 3; ++Piece)
		{
			UStaticMeshComponent* Ghost = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("Ghost_%d_%d"), T, Piece));
			Ghost->SetupAttachment(RootScene);
			UStaticMesh* Mesh = Piece == 2 ? BeamAsset.Object : PostAsset.Object;
			Ghost->SetStaticMesh(Mesh);
			for (int32 M = 0; Mesh && M < Mesh->GetStaticMaterials().Num(); ++M)
			{
				Ghost->SetMaterial(M, GhostAsset.Object);
			}
			Ghost->SetCastShadow(false);
			Ghost->SetVisibility(false);
			Ghost->SetCollisionResponseToAllChannels(ECR_Ignore);
			Ghost->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
			Ghost->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Ghosts.Add(Ghost);
		}
		UProceduralMeshComponent* Crack = CreateDefaultSubobject<UProceduralMeshComponent>(*FString::Printf(TEXT("Crack_%d"), T));
		Crack->SetupAttachment(RootScene);
		Crack->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Crack->SetCastShadow(false);
		Cracks.Add(Crack);
	}
}

void ATunnelMine::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ATunnelMine, Tunnels);
}

ATunnelMine* ATunnelMine::Get(const UWorld* World)
{
	if (World)
	{
		for (TActorIterator<ATunnelMine> It(World); It; ++It)
		{
			return *It;
		}
	}
	return nullptr;
}

const FTunnelMineRow& ATunnelMine::Settings() const
{
	static const FTunnelMineRow Fallback;
	const FTunnelMineRow* Found = SettingsTable ? SettingsTable->FindRow<FTunnelMineRow>(TEXT("Default"), TEXT("TunnelMine"), false) : nullptr;
	return Found ? *Found : Fallback;
}

float ATunnelMine::Now() const
{
	const UWorld* World = GetWorld();
	const AGameStateBase* GS = World ? World->GetGameState() : nullptr;
	return GS ? static_cast<float>(GS->GetServerWorldTimeSeconds()) : (World ? World->GetTimeSeconds() : 0.f);
}

void ATunnelMine::BeginPlay()
{
	Super::BeginPlay();
	if (Tunnels.Num() != NumTunnels)
	{
		// The untouched mine stands at once on every machine, so nobody falls while the real state is on its way
		Tunnels.Reset();
		Tunnels.AddDefaulted(NumTunnels);
		for (FTunnelState& S : Tunnels)
		{
			S.Dig.Init(0, FaceW * FaceH);
		}
	}
	if (!bBuilt)
	{
		BuildAll();
	}
	if (HasAuthority())
	{
		NewTrip();
		GetWorldTimerManager().SetTimer(StepTimer, this, &ATunnelMine::ServerStep, 0.25f, true);
	}
}

void ATunnelMine::OnRep_Tunnels()
{
	if (Tunnels.Num() != NumTunnels)
	{
		return;
	}
	if (bBuilt)
	{
		ShowChanges();
	}
	else if (HasActorBegunPlay())
	{
		BuildAll();
	}
}

// =====================================================================================================================
// Shape
// =====================================================================================================================

float ATunnelMine::TunnelX(int32 T) const { return TunnelXs[T]; }
float ATunnelMine::TunnelSide(int32 T) const { return TunnelSides[T]; }

FVector ATunnelMine::ToLocal(int32 T, float U, float V, float Z) const
{
	return FVector(TunnelXs[T] + U, TunnelSides[T] * V, Z);
}

float ATunnelMine::FaceV(int32 T) const
{
	return MouthV + SliceCm * Tunnels[T].Open;
}

float ATunnelMine::DugDepthAt(int32 T, float U, float Z) const
{
	const TArray<uint8>& Dig = Tunnels[T].Dig;
	if (Dig.Num() != FaceW * FaceH)
	{
		return 0.f;
	}
	const float X = FMath::Clamp((U + TunnelHalfWidth) / (2.f * TunnelHalfWidth), 0.f, 1.f) * (FaceW - 1);
	const float Y = FMath::Clamp(Z / TunnelHeight, 0.f, 1.f) * (FaceH - 1);
	const int32 X0 = FMath::Min(static_cast<int32>(X), FaceW - 2);
	const int32 Y0 = FMath::Min(static_cast<int32>(Y), FaceH - 2);
	const float FX = X - X0;
	const float FY = Y - Y0;
	const float Low = FMath::Lerp<float>(Dig[Y0 * FaceW + X0], Dig[Y0 * FaceW + X0 + 1], FX);
	const float High = FMath::Lerp<float>(Dig[(Y0 + 1) * FaceW + X0], Dig[(Y0 + 1) * FaceW + X0 + 1], FX);
	return FMath::Lerp(Low, High, FY) / 255.f * SliceCm;
}

float ATunnelMine::RockAt(const FVector& P) const
{
	const float AbsX = FMath::Abs(P.X);
	const float AbsY = FMath::Abs(P.Y);

	float Air = FMath::Max(Passage(AbsY, P.Z, GalleryHalfWidth, GalleryHeight, 80.f), AbsX - GalleryHalfLength);

	const float HallSide = FMath::Sqrt(FMath::Square(FMath::Max(AbsX - (HallHalfX - 120.f), 0.f)) + FMath::Square(FMath::Max(AbsY - (HallHalfY - 120.f), 0.f))) - 120.f;
	Air = FMath::Min(Air, Passage(HallSide, P.Z, 0.f, HallHeight, 110.f));

	const float Rough = Waves(P, 62.f);
	for (int32 T = 0; T < NumTunnels; ++T)
	{
		const float U = FMath::Abs(P.X - TunnelXs[T]);
		const float V = P.Y * TunnelSides[T];
		if (U < TunnelHalfWidth + 90.f && V > 0.f)
		{
			const float Face = FaceV(T) + DugDepthAt(T, P.X - TunnelXs[T], P.Z);
			const float Along = FMath::Max(V - Face + 26.f * (Rough - 0.5f), 100.f - V);
			Air = FMath::Min(Air, FMath::Max(Passage(U, P.Z, TunnelHalfWidth, TunnelHeight, 70.f), Along));
		}
	}

	// Walls and ceiling are rough outwards only, so the passages never get narrower than their size; the floor stays walkable
	const float WallPart = FMath::SmoothStep(10.f, 90.f, static_cast<float>(P.Z));
	Air -= 30.f * Rough * WallPart;
	return FMath::Max(Air, -(static_cast<float>(P.Z) + 7.f * Waves(P, 95.f)));
}

float ATunnelMine::FindFaceV(int32 T, float U, float Z) const
{
	for (float V = FaceV(T) - 40.f; V < FaceV(T) + SliceCm + 40.f; V += 4.f)
	{
		if (RockAt(ToLocal(T, U, V, Z)) > 0.f)
		{
			return V;
		}
	}
	return FaceV(T) + SliceCm;
}

void ATunnelMine::BuildChunk(UProceduralMeshComponent* Mesh, const FIntVector& From, const FIntVector& To)
{
	if (!Mesh)
	{
		return;
	}
	// One node more on every side, for the normals
	const FIntVector Size(To.X - From.X + 3, To.Y - From.Y + 3, To.Z - From.Z + 3);
	TArray<float> Rock;
	Rock.SetNumUninitialized(Size.X * Size.Y * Size.Z);
	auto Index = [&Size](int32 X, int32 Y, int32 Z) { return (Z * Size.Y + Y) * Size.X + X; };
	for (int32 Z = 0; Z < Size.Z; ++Z)
	{
		for (int32 Y = 0; Y < Size.Y; ++Y)
		{
			for (int32 X = 0; X < Size.X; ++X)
			{
				Rock[Index(X, Y, Z)] = RockAt(FVector(From.X + X - 1, From.Y + Y - 1, From.Z + Z - 1) * TunnelStep);
			}
		}
	}

	TArray<FVector> Vertices;
	TArray<int32> Triangles;
	TArray<FVector> Normals;
	TArray<FVector2D> UVs;
	TArray<FLinearColor> Colors;
	TArray<FProcMeshTangent> Tangents;
	TMap<uint64, int32> Known; // vertices shared by triangles that project the texture along the same axis

	auto Gradient = [&](const FIntVector& N)
	{
		return FVector(Rock[Index(N.X + 1, N.Y, N.Z)] - Rock[Index(N.X - 1, N.Y, N.Z)],
			Rock[Index(N.X, N.Y + 1, N.Z)] - Rock[Index(N.X, N.Y - 1, N.Z)],
			Rock[Index(N.X, N.Y, N.Z + 1)] - Rock[Index(N.X, N.Y, N.Z - 1)]);
	};
	struct FEdgePoint
	{
		FVector P;
		FVector N;
		uint32 A = 0;
		uint32 B = 0;
	};
	auto Cut = [&](const FIntVector& NA, const FIntVector& NB)
	{
		const int32 IA = Index(NA.X, NA.Y, NA.Z);
		const int32 IB = Index(NB.X, NB.Y, NB.Z);
		const float RA = Rock[IA];
		const float RB = Rock[IB];
		const float T = FMath::IsNearlyEqual(RA, RB) ? 0.5f : FMath::Clamp(RA / (RA - RB), 0.02f, 0.98f);
		FEdgePoint E;
		E.P = (FVector(From) - FVector::OneVector + FMath::Lerp(FVector(NA), FVector(NB), T)) * TunnelStep;
		E.N = -FMath::Lerp(Gradient(NA), Gradient(NB), T).GetSafeNormal(); // out of the rock, into the air
		E.A = FMath::Min(IA, IB);
		E.B = FMath::Max(IA, IB);
		return E;
	};
	auto Emit = [&](const FEdgePoint& A, const FEdgePoint& B, const FEdgePoint& C)
	{
		const FVector Face = FVector::CrossProduct(B.P - A.P, C.P - A.P);
		if (Face.SizeSquared() < 1e-3)
		{
			return;
		}
		const FVector Mean = A.N + B.N + C.N;
		const bool bFlip = FVector::DotProduct(Face, Mean) < 0.f;
		const FVector AbsN = Mean.GetAbs();
		const int32 Axis = AbsN.Z >= AbsN.X && AbsN.Z >= AbsN.Y ? 2 : (AbsN.X >= AbsN.Y ? 0 : 1);
		auto Vertex = [&](const FEdgePoint& E)
		{
			const bool bNegative = Mean[Axis] < 0.f;
			const uint64 Key = (static_cast<uint64>(E.A) << 34) | (static_cast<uint64>(E.B) << 4) | (Axis * 2 + (bNegative ? 1 : 0));
			if (const int32* Found = Known.Find(Key))
			{
				return *Found;
			}
			const int32 New = Vertices.Add(E.P);
			Normals.Add(E.N);
			Colors.Add(FLinearColor::White);
			switch (Axis)
			{
			case 0:
				UVs.Add(FVector2D(E.P.Y, E.P.Z) / 220.f);
				Tangents.Add(FProcMeshTangent(FVector::YAxisVector, bNegative));
				break;
			case 1:
				UVs.Add(FVector2D(E.P.X, E.P.Z) / 220.f);
				Tangents.Add(FProcMeshTangent(FVector::XAxisVector, !bNegative));
				break;
			default:
				UVs.Add(FVector2D(E.P.X, E.P.Y) / 220.f);
				Tangents.Add(FProcMeshTangent(FVector::XAxisVector, bNegative));
				break;
			}
			Known.Add(Key, New);
			return New;
		};
		Triangles.Add(Vertex(A));
		Triangles.Add(Vertex(bFlip ? C : B));
		Triangles.Add(Vertex(bFlip ? B : C));
	};

	for (int32 Z = 1; Z < Size.Z - 2 + 0; ++Z)
	{
		for (int32 Y = 1; Y < Size.Y - 2 + 0; ++Y)
		{
			for (int32 X = 1; X < Size.X - 2 + 0; ++X)
			{
				const FIntVector Cell(X, Y, Z);
				float Val[8];
				int32 NumRock = 0;
				for (int32 C = 0; C < 8; ++C)
				{
					Val[C] = Rock[Index(X + Corners[C].X, Y + Corners[C].Y, Z + Corners[C].Z)];
					NumRock += Val[C] >= 0.f ? 1 : 0;
				}
				if (NumRock == 0 || NumRock == 8)
				{
					continue;
				}
				for (const int32(&Tet)[4] : TunnelTets)
				{
					int32 In[4], Out[4], NumIn = 0, NumOut = 0;
					for (const int32 C : Tet)
					{
						if (Val[C] >= 0.f) { In[NumIn++] = C; }
						else { Out[NumOut++] = C; }
					}
					auto On = [&](int32 A, int32 B) { return Cut(Cell + Corners[A], Cell + Corners[B]); };
					if (NumIn == 1)
					{
						Emit(On(In[0], Out[0]), On(In[0], Out[1]), On(In[0], Out[2]));
					}
					else if (NumIn == 3)
					{
						Emit(On(Out[0], In[0]), On(Out[0], In[1]), On(Out[0], In[2]));
					}
					else if (NumIn == 2)
					{
						const FEdgePoint P00 = On(In[0], Out[0]);
						const FEdgePoint P01 = On(In[0], Out[1]);
						const FEdgePoint P10 = On(In[1], Out[0]);
						const FEdgePoint P11 = On(In[1], Out[1]);
						Emit(P00, P01, P11);
						Emit(P00, P11, P10);
					}
				}
			}
		}
	}

	if (Triangles.Num() == 0)
	{
		Mesh->ClearAllMeshSections();
		return;
	}
	Mesh->CreateMeshSection_LinearColor(0, Vertices, Triangles, Normals, UVs, Colors, Tangents, true);
	Mesh->SetMaterial(0, RockMaterial);
}

void ATunnelMine::BuildGalleryChunk(int32 K)
{
	// 9 chunks of 600 cm are centred on the hall
	const int32 FromX = (K * GalleryChunkCells) - (NumGalleryChunks * GalleryChunkCells) / 2;
	BuildChunk(GalleryChunks[K], FIntVector(FromX, -GallerySideCells, BottomCell), FIntVector(FromX + GalleryChunkCells, GallerySideCells, TopCell));
}

void ATunnelMine::BuildTunnelChunk(int32 T, int32 K)
{
	const int32 CX = FMath::RoundToInt(TunnelXs[T] / TunnelStep);
	const int32 V0 = GallerySideCells + K * TunnelChunkCells;
	const int32 V1 = V0 + TunnelChunkCells;
	const bool bUp = TunnelSides[T] > 0.f;
	BuildChunk(TunnelChunks[T * NumTunnelChunks + K], FIntVector(CX - TunnelSideCells, bUp ? V0 : -V1, BottomCell),
		FIntVector(CX + TunnelSideCells, bUp ? V1 : -V0, TopCell));
}

void ATunnelMine::BuildCrack(int32 T)
{
	UProceduralMeshComponent* Mesh = Cracks[T];
	const FTunnelState& S = Tunnels[T];
	if (S.Support != AllPieces || S.Open > FMath::Clamp(Settings().SlicesPerTunnel, 1, MaxSlices))
	{
		Mesh->ClearAllMeshSections();
		return;
	}

	// Jagged arms running out from the middle, laid on the face a few centimetres in front of the rock
	const float CU = (S.CrackU / 255.f - 0.5f) * 2.f * (TunnelHalfWidth - 45.f);
	const float CZ = 45.f + S.CrackZ / 255.f * 175.f;
	FRandomStream Rand(S.CrackU * 256 + S.CrackZ + T * 7919);
	TArray<FVector> Vertices;
	TArray<int32> Triangles;
	TArray<FVector> Normals;
	TArray<FVector2D> UVs;
	const FVector Out(0.f, -TunnelSides[T], 0.f);
	auto Put = [&](const FVector2D& At)
	{
		const float U = FMath::Clamp<float>(At.X, -TunnelHalfWidth + 8.f, TunnelHalfWidth - 8.f);
		const float Z = FMath::Clamp<float>(At.Y, 12.f, TunnelHeight - 40.f);
		Normals.Add(Out);
		UVs.Add(At / 100.f);
		return Vertices.Add(ToLocal(T, U, FindFaceV(T, U, Z) - 7.f, Z));
	};
	// Each arm is a thin zigzag that tapers to nothing; every second one forks
	TFunction<void(FVector2D, float, float, int32, bool)> Arm = [&](FVector2D At, float Angle, float Width, int32 Joints, bool bFork)
	{
		int32 LastA = INDEX_NONE;
		int32 LastB = INDEX_NONE;
		const float Heading = Angle;
		for (int32 Joint = 0; Joint <= Joints; ++Joint)
		{
			const FVector2D Dir(FMath::Cos(Angle), FMath::Sin(Angle));
			const FVector2D Side(-Dir.Y, Dir.X);
			const float Half = Width * (1.f - static_cast<float>(Joint) / Joints) + 0.15f;
			const int32 A = Put(At + Side * Half);
			const int32 B = Put(At - Side * Half);
			if (LastA != INDEX_NONE)
			{
				// Both windings, so it shows from either side of the tunnel
				Triangles.Append({ LastA, LastB, A, A, LastB, B, LastA, A, LastB, A, B, LastB });
			}
			LastA = A;
			LastB = B;
			if (bFork && Joint == 2)
			{
				Arm(At, Heading + (Rand.FRand() < 0.5f ? 0.8f : -0.8f), Half * 0.7f, 4, false);
			}
			At += Dir * Rand.FRandRange(5.f, 10.f);
			Angle = Heading + (Joint % 2 ? 1.f : -1.f) * Rand.FRandRange(0.35f, 0.95f);
		}
	};
	constexpr int32 Arms = 5;
	for (int32 i = 0; i < Arms; ++i)
	{
		Arm(FVector2D(CU, CZ), (i + Rand.FRandRange(-0.3f, 0.3f)) * UE_TWO_PI / Arms, 3.f, 7, i % 2 == 0);
	}
	Mesh->CreateMeshSection_LinearColor(0, Vertices, Triangles, Normals, UVs, {}, {}, false);
	if (!Cast<UMaterialInstanceDynamic>(Mesh->GetMaterial(0)))
	{
		if (UMaterialInterface* Glow = URYTactileFX::GlowMaterial())
		{
			UMaterialInstanceDynamic* MID = UMaterialInstanceDynamic::Create(Glow, this);
			MID->SetVectorParameterValue(TEXT("Color"), FLinearColor(1.f, 0.62f, 0.22f));
			MID->SetScalarParameterValue(TEXT("Glow"), 3.f);
			Mesh->SetMaterial(0, MID);
		}
	}
}

void ATunnelMine::BuildAll()
{
	bBuilt = true;
	auto MakeChunk = [this](const TCHAR* Kind, int32 Index)
	{
		// Same name on every machine: characters stand on these, and the server's corrections name what they stand on
		UProceduralMeshComponent* C = NewObject<UProceduralMeshComponent>(this, *FString::Printf(TEXT("Rock_%s_%d"), Kind, Index));
		C->SetNetAddressable();
		C->SetupAttachment(RootScene);
		C->bUseComplexAsSimpleCollision = true;
		C->SetCollisionProfileName(TEXT("BlockAll"));
		C->RegisterComponent();
		return C;
	};
	while (GalleryChunks.Num() < NumGalleryChunks)
	{
		GalleryChunks.Add(MakeChunk(TEXT("Gallery"), GalleryChunks.Num()));
	}
	while (TunnelChunks.Num() < NumTunnels * NumTunnelChunks)
	{
		TunnelChunks.Add(MakeChunk(TEXT("Tunnel"), TunnelChunks.Num()));
	}
	for (int32 K = 0; K < NumGalleryChunks; ++K)
	{
		BuildGalleryChunk(K);
	}
	for (int32 T = 0; T < NumTunnels; ++T)
	{
		for (int32 K = 0; K < NumTunnelChunks; ++K)
		{
			BuildTunnelChunk(T, K);
		}
		BuildCrack(T);
	}
	// The first floor had to be solid at once; from now on the old collision stays until the new one is cooked
	for (const TArray<TObjectPtr<UProceduralMeshComponent>>* List : { &GalleryChunks, &TunnelChunks })
	{
		for (UProceduralMeshComponent* C : *List)
		{
			C->bUseAsyncCooking = true;
		}
	}
	NextDust.Init(0.f, NumTunnels);
	Shown = Tunnels;
	ShowSupports();
}

void ATunnelMine::ShowChanges()
{
	bool bSupports = false;
	for (int32 T = 0; T < NumTunnels; ++T)
	{
		const FTunnelState& New = Tunnels[T];
		const FTunnelState Old = Shown[T];
		const bool bRock = New.Open != Old.Open || New.Dig != Old.Dig;
		if (bRock)
		{
			const float FromV = MouthV + SliceCm * FMath::Min(New.Open, Old.Open) - 60.f;
			const float ToV = MouthV + SliceCm * (FMath::Max(New.Open, Old.Open) + 1) + 60.f;
			const float FirstV = GallerySideCells * TunnelStep;
			const int32 K0 = FMath::Clamp(FMath::FloorToInt((FromV - FirstV) / SliceCm), 0, NumTunnelChunks - 1);
			const int32 K1 = FMath::Clamp(FMath::FloorToInt((ToV - FirstV) / SliceCm), 0, NumTunnelChunks - 1);
			for (int32 K = K0; K <= K1; ++K)
			{
				BuildTunnelChunk(T, K);
			}
		}
		if (bRock || New.Support != Old.Support || New.CrackU != Old.CrackU || New.CrackZ != Old.CrackZ)
		{
			BuildCrack(T);
		}
		bSupports |= bRock || New.Support != Old.Support || New.Richness != Old.Richness;
	}
	Shown = Tunnels;
	if (bSupports)
	{
		ShowSupports();
	}
}

void ATunnelMine::ShowSupports()
{
	TArray<FTransform> PostAt, BeamAt, LampAt, OreAt;
	TArray<FVector> LightAt;

	for (const float X : GalleryFrames)
	{
		for (const float Side : { -1.f, 1.f })
		{
			PostAt.Add(FTransform(FRotator(0.f, 90.f, 0.f), FVector(X, Side * 226.f, 155.f), FVector(1.15f, 1.15f, 1.5f)));
		}
		BeamAt.Add(FTransform(FRotator(0.f, 90.f, 0.f), FVector(X, 0.f, 318.f), FVector(2.35f, 1.2f, 1.2f)));
		LampAt.Add(FTransform(FVector(X, 0.f, 306.f)));
		LightAt.Add(FVector(X, 0.f, 262.f));
	}
	for (const FVector2D& Corner : { FVector2D(-290.f, -240.f), FVector2D(290.f, 240.f), FVector2D(-290.f, 240.f), FVector2D(290.f, -240.f) })
	{
		LampAt.Add(FTransform(FQuat::Identity, FVector(Corner, 400.f), FVector(1.5f)));
		LightAt.Add(FVector(Corner, 330.f));
	}

	const int32 Slices = FMath::Clamp(Settings().SlicesPerTunnel, 1, MaxSlices);
	for (int32 T = 0; T < NumTunnels; ++T)
	{
		const FTunnelState& S = Tunnels[T];
		for (int32 Slice = 0; Slice < S.Open; ++Slice)
		{
			const bool bDeepest = Slice == S.Open - 1;
			const uint8 Have = bDeepest ? S.Support : AllPieces;
			const float V = MouthV + SliceCm * Slice + 0.5f * SliceCm;
			const FTransform Pieces[3] = {
				FTransform(FRotator(0.f, 4.f, 0.f), ToLocal(T, -141.f, V, 130.f), FVector(1.f, 1.f, 1.27f)),
				FTransform(FRotator(0.f, -6.f, 0.f), ToLocal(T, 141.f, V, 130.f), FVector(1.f, 1.f, 1.27f)),
				FTransform(FRotator::ZeroRotator, ToLocal(T, 0.f, V, 271.f), FVector(1.5f, 1.1f, 1.1f)) };
			for (int32 Piece = 0; Piece < 3; ++Piece)
			{
				const bool bBuiltPiece = (Have & (1 << Piece)) != 0;
				if (bBuiltPiece)
				{
					(Piece == 2 ? BeamAt : PostAt).Add(Pieces[Piece]);
				}
				if (bDeepest)
				{
					// The beam waits for its two posts
					const bool bGhost = !bBuiltPiece && (Piece != 2 || (Have & 3) == 3);
					UStaticMeshComponent* Ghost = Ghosts[T * 3 + Piece];
					Ghost->SetRelativeTransform(Pieces[Piece]);
					Ghost->SetVisibility(bGhost);
					Ghost->SetCollisionEnabled(bGhost ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
				}
			}
			if (Have == AllPieces)
			{
				LampAt.Add(FTransform(ToLocal(T, 0.f, V, 260.f)));
				LightAt.Add(ToLocal(T, 0.f, V, 212.f));
			}
		}

		// Ore in the face gives a richer tunnel away
		if (S.Open <= Slices)
		{
			static const FVector2D Spots[4] = { {-82.f, 105.f}, {88.f, 190.f}, {60.f, 62.f}, {-45.f, 215.f} };
			const FQuat OutOfFace = FRotationMatrix::MakeFromZ(FVector(0.f, -TunnelSides[T], 0.f)).ToQuat();
			for (int32 N = 0; N < S.Richness * 2; ++N)
			{
				const float U = Spots[N].X;
				const float Z = Spots[N].Y;
				OreAt.Add(FTransform(OutOfFace * FQuat(FVector::UpVector, 1.9f * N + T), ToLocal(T, U, FindFaceV(T, U, Z) + 9.f, Z), FVector(0.27f + 0.05f * (N % 3))));
			}
		}
	}

	auto Fill = [](UInstancedStaticMeshComponent* C, const TArray<FTransform>& At)
	{
		C->ClearInstances();
		C->AddInstances(At, false);
	};
	Fill(Posts, PostAt);
	Fill(Beams, BeamAt);
	Fill(Lamps, LampAt);
	Fill(OreLumps, OreAt);

	while (SliceLights.Num() < LightAt.Num())
	{
		UPointLightComponent* L = NewObject<UPointLightComponent>(this);
		L->SetupAttachment(RootScene);
		L->SetMobility(EComponentMobility::Movable);
		L->SetIntensityUnits(ELightUnits::Candelas);
		L->SetIntensity(24.f);
		L->SetLightColor(FLinearColor(1.f, 0.62f, 0.3f));
		L->SetAttenuationRadius(950.f);
		L->SetCastShadows(false); // many lanterns; the flashlight gives the shadows
		L->MaxDrawDistance = 3200.f;
		L->MaxDistanceFadeRange = 500.f;
		L->RegisterComponent();
		SliceLights.Add(L);
	}
	for (int32 i = 0; i < SliceLights.Num(); ++i)
	{
		const bool bUsed = LightAt.IsValidIndex(i);
		SliceLights[i]->SetVisibility(bUsed);
		if (bUsed)
		{
			SliceLights[i]->SetRelativeLocation(LightAt[i]);
		}
	}
}

// =====================================================================================================================
// Ways through the mine
// =====================================================================================================================

int32 ATunnelMine::GetTunnelAt(const FVector& WorldLoc) const
{
	const FVector P = GetActorTransform().InverseTransformPosition(WorldLoc);
	for (int32 T = 0; T < NumTunnels; ++T)
	{
		if (FMath::Abs(P.X - TunnelXs[T]) < TunnelHalfWidth + 45.f && P.Y * TunnelSides[T] > GalleryHalfWidth - 15.f)
		{
			return T;
		}
	}
	return INDEX_NONE;
}

FVector ATunnelMine::GetWayPoint(const FVector& FromWorld, const FVector& ToWorld) const
{
	const FTransform& Xf = GetActorTransform();
	const FVector From = Xf.InverseTransformPosition(FromWorld);
	FVector To = Xf.InverseTransformPosition(ToWorld);
	const int32 FromT = GetTunnelAt(FromWorld);
	const int32 ToT = GetTunnelAt(ToWorld);
	if (FromT == ToT && FromT != INDEX_NONE)
	{
		return ToWorld;
	}
	if (FromT != INDEX_NONE)
	{
		return Xf.TransformPosition(ToLocal(FromT, 0.f, GalleryHalfWidth - 60.f, From.Z));
	}
	if (ToT != INDEX_NONE)
	{
		const FVector Mouth = ToLocal(ToT, 0.f, GalleryHalfWidth - 60.f, From.Z);
		if (FMath::Abs(From.X - Mouth.X) < 90.f)
		{
			return ToWorld;
		}
		To = Mouth;
	}
	// The cage stands in the middle of the hall: go round it by the corner that makes the shortest way
	const FBox Cage(FVector(-170.f, -170.f, -10.f), FVector(170.f, 170.f, 10.f));
	auto Clear = [&Cage](const FVector2D& A, const FVector2D& B)
	{
		return !FMath::LineBoxIntersection(Cage, FVector(A, 0.f), FVector(B, 0.f), FVector(B - A, 0.f));
	};
	const FVector2D A(From.X, From.Y);
	const FVector2D B(To.X, To.Y);
	if (!Clear(A, B) && (FMath::Abs(B.X) > 170.f || FMath::Abs(B.Y) > 170.f))
	{
		double Shortest = TNumericLimits<double>::Max();
		FVector2D Best = B;
		for (const FVector2D& Corner : { FVector2D(-215.f, -235.f), FVector2D(-215.f, 235.f), FVector2D(215.f, -235.f), FVector2D(215.f, 235.f) })
		{
			if (FVector2D::Distance(A, Corner) < 50.0)
			{
				continue; // already there and still no view of the goal: on to the next one
			}
			const double Way = FVector2D::Distance(A, Corner) + FVector2D::Distance(Corner, B) + (Clear(Corner, B) ? 0.0 : 400.0) + (Clear(A, Corner) ? 0.0 : 5000.0);
			if (Way < Shortest)
			{
				Shortest = Way;
				Best = Corner;
			}
		}
		return Xf.TransformPosition(FVector(Best, From.Z));
	}
	return Xf.TransformPosition(To);
}

float ATunnelMine::GetWayLength(const FVector& FromWorld, const FVector& ToWorld) const
{
	const int32 FromT = GetTunnelAt(FromWorld);
	const int32 ToT = GetTunnelAt(ToWorld);
	if (FromT == ToT)
	{
		return FVector::Dist2D(FromWorld, ToWorld);
	}
	const FTransform& Xf = GetActorTransform();
	float Length = 0.f;
	FVector A = FromWorld;
	FVector B = ToWorld;
	if (FromT != INDEX_NONE)
	{
		const FVector Mouth = Xf.TransformPosition(ToLocal(FromT, 0.f, GalleryHalfWidth - 60.f, 0.f));
		Length += FVector::Dist2D(A, Mouth);
		A = Mouth;
	}
	if (ToT != INDEX_NONE)
	{
		const FVector Mouth = Xf.TransformPosition(ToLocal(ToT, 0.f, GalleryHalfWidth - 60.f, 0.f));
		Length += FVector::Dist2D(B, Mouth);
		B = Mouth;
	}
	return Length + FVector::Dist2D(A, B);
}

FVector ATunnelMine::GetGalleryEnd(const FVector& NearWorld) const
{
	const bool bLeft = GetActorTransform().InverseTransformPosition(NearWorld).X < 0.f;
	return GetActorTransform().TransformPosition(FVector(bLeft ? -GalleryHalfLength + 70.f : GalleryHalfLength - 70.f, 0.f, 40.f));
}

FVector ATunnelMine::GetHallWakeLocation() const
{
	return GetActorTransform().TransformPosition(FVector(-330.f, FMath::FRandRange(-160.f, 160.f), 110.f));
}

// =====================================================================================================================
// Server
// =====================================================================================================================

void ATunnelMine::Changed()
{
	ForceNetUpdate();
	if (bBuilt)
	{
		ShowChanges(); // OnRep does not run on the server
	}
}

void ATunnelMine::NewTrip()
{
	// One rich, one poor and three ordinary tunnels, in a new order every trip
	TArray<uint8> Kinds = { 0, 1, 1, 1, 2 };
	for (int32 i = Kinds.Num() - 1; i > 0; --i)
	{
		Kinds.Swap(i, FMath::RandRange(0, i));
	}
	Tunnels.Reset();
	Emptied.Init(0, NumTunnels);
	for (int32 T = 0; T < NumTunnels; ++T)
	{
		FTunnelState& S = Tunnels.AddDefaulted_GetRef();
		S.Richness = Kinds[T];
		S.Dig.Init(0, FaceW * FaceH);
	}
	for (int32 T = 0; T < NumTunnels; ++T)
	{
		PlaceCrack(T);
	}
	if (GetWorld() && GetWorld()->IsGameWorld())
	{
		NextRatAt = Now() + Settings().RatEverySeconds;
		SpawnStartCreatures();
	}
	Changed();
}

void ATunnelMine::PlaceCrack(int32 T)
{
	// Where the rock still stands out most of a few random places, so following the crack digs the face evenly
	FTunnelState& S = Tunnels[T];
	float Least = TNumericLimits<float>::Max();
	const uint8 OldU = S.CrackU;
	const uint8 OldZ = S.CrackZ;
	for (int32 Try = 0; Try < 8; ++Try)
	{
		const uint8 U = static_cast<uint8>(FMath::RandRange(0, 255));
		const uint8 Z = static_cast<uint8>(FMath::RandRange(0, 255));
		if (FMath::Abs(U - OldU) + FMath::Abs(Z - OldZ) < 60)
		{
			continue;
		}
		const float Depth = DugDepthAt(T, (U / 255.f - 0.5f) * 2.f * (TunnelHalfWidth - 45.f), 45.f + Z / 255.f * 175.f);
		if (Depth < Least)
		{
			Least = Depth;
			S.CrackU = U;
			S.CrackZ = Z;
		}
	}
}

void ATunnelMine::HandlePickaxeHit(ACH_Prisoner* Miner, const FVector& HitWorldLoc)
{
	if (!HasAuthority() || !Miner || Tunnels.Num() != NumTunnels)
	{
		return;
	}
	if (URYWorkCoopSubsystem* Coop = URYWorkCoopSubsystem::Get(this))
	{
		Coop->NoteWork(Miner->GetController(), EWorkJobType::Mining, HitWorldLoc);
	}
	for (TActorIterator<AMineCreature> It(GetWorld()); It; ++It)
	{
		It->HearNoise(HitWorldLoc);
	}

	const FVector P = GetActorTransform().InverseTransformPosition(HitWorldLoc);
	const int32 T = GetTunnelAt(HitWorldLoc);
	if (T == INDEX_NONE || P.Y * TunnelSides[T] < FaceV(T) - 50.f)
	{
		Multicast_FX(HitWorldLoc, 0);
		TellPlayer(Miner, TEXT("Burası sert ana kaya. Tünelin sonundaki duvarı kaz!"), ENotifySeverity::Warning);
		return;
	}

	const FTunnelMineRow& Set = Settings();
	const int32 Slices = FMath::Clamp(Set.SlicesPerTunnel, 1, MaxSlices);
	FTunnelState& S = Tunnels[T];
	if (S.Support != AllPieces)
	{
		// Hammering under a bare ceiling makes it worse
		Multicast_FX(HitWorldLoc, 0);
		S.CollapseAt = FMath::Min(S.CollapseAt, FMath::Max(Now() + 3.f, S.CollapseAt - 2.f));
		ForceNetUpdate();
		TellPlayer(Miner, TEXT("Önce desteği kur: iki direk, bir kiriş! Vurdukça tavan daha çabuk çöküyor!"), ENotifySeverity::Danger);
		return;
	}
	if (S.Open > Slices)
	{
		Multicast_FX(HitWorldLoc, 0);
		TellPlayer(Miner, TEXT("Tünelin sonu. Başka bir tünel dene."), ENotifySeverity::Info);
		return;
	}

	const float U = FMath::Clamp<float>(P.X - TunnelXs[T], -TunnelHalfWidth, TunnelHalfWidth);
	const float Z = FMath::Clamp<float>(P.Z, 0.f, TunnelHeight);
	const float CU = (S.CrackU / 255.f - 0.5f) * 2.f * (TunnelHalfWidth - 45.f);
	const float CZ = 45.f + S.CrackZ / 255.f * 175.f;
	const bool bCrack = FMath::Square(U - CU) + FMath::Square(Z - CZ) < FMath::Square(38.f);
	const float Depth = bCrack ? Set.CrackDepthCm : Set.DigDepthCm;
	const float Wide = bCrack ? 80.f : 66.f;

	float Sum = 0.f;
	for (int32 Y = 0; Y < FaceH; ++Y)
	{
		for (int32 X = 0; X < FaceW; ++X)
		{
			const float NodeU = -TunnelHalfWidth + 2.f * TunnelHalfWidth * X / (FaceW - 1);
			const float NodeZ = TunnelHeight * Y / (FaceH - 1);
			const float Cut = Depth * FMath::Exp(-(FMath::Square(NodeU - U) + FMath::Square(NodeZ - Z)) / (2.f * Wide * Wide));
			uint8& Node = S.Dig[Y * FaceW + X];
			Node = static_cast<uint8>(FMath::Clamp(Node + FMath::RoundToInt(Cut / SliceCm * 255.f), 0, 255));
			Sum += Node / 255.f;
		}
	}
	const float Done = Sum / (FaceW * FaceH) / FMath::Max(0.1f, Set.OpenAtFraction);
	Multicast_FX(HitWorldLoc, bCrack ? 1 : 0);

	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Miner->GetController()))
	{
		PC->Client_ShowWorkProgress(FText::FromString(FString::Printf(TEXT("%sDILIM %d / %d"), bCrack ? TEXT("ÇATLAK!  ") : TEXT(""), static_cast<int32>(S.Open), Slices)), FMath::Min(1.f, Done));
	}
	if (Done >= 1.f)
	{
		OpenSlice(T, Miner);
		return;
	}
	if (bCrack)
	{
		PlaceCrack(T);
	}
	Changed();
}

void ATunnelMine::OpenSlice(int32 T, ACH_Prisoner* Miner)
{
	const FTunnelMineRow& Set = Settings();
	FTunnelState& S = Tunnels[T];
	const int32 Slice = S.Open; // 1 = the first dug one
	S.Open += 1;
	S.Support = 0;
	S.Dig.Init(0, FaceW * FaceH);
	const int32 Players = GetWorld()->GetGameState() ? GetWorld()->GetGameState()->PlayerArray.Num() : 1;
	const float Seconds = FMath::Max(12.f, Set.CeilingSeconds - Set.CeilingSecondsLessPerSlice * (Slice - 1)) * (Players <= 1 ? Set.SoloTimeFactor : 1.f);
	S.CrackleFrom = Now();
	S.CollapseAt = Now() + Seconds;
	PlaceCrack(T);
	Changed();

	const FVector Middle = GetActorTransform().TransformPosition(ToLocal(T, 0.f, FaceV(T) - 0.5f * SliceCm, 120.f));
	Multicast_FX(Middle, 2);

	// Ore for this slice, thrown towards the miner
	const bool bFresh = Slice > Emptied[T];
	Emptied[T] = FMath::Max(Emptied[T], static_cast<uint8>(Slice));
	const int32 Iron = bFresh ? (Set.IronPerSlice + (Slice - 1) / 2) * S.Richness : 0;
	for (int32 i = 0; i < Iron; ++i)
	{
		FInventoryItemData Ore;
		Ore.ItemId = FName(TEXT("IronOre"));
		Ore.DisplayName = FText::FromString(TEXT("Demir Cevheri"));
		Ore.Category = EItemCategory::LegalQuota;
		Ore.BaseValue = 35;
		Ore.Quantity = 1;
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
		const FVector At = Middle + FVector(FMath::FRandRange(-80.f, 80.f), 0.f, FMath::FRandRange(-30.f, 40.f));
		if (AItemPickupActor* Pickup = GetWorld()->SpawnActor<AItemPickupActor>(AItemPickupActor::StaticClass(), At, FRotator::ZeroRotator, Params))
		{
			const FVector Toss = Miner ? (Miner->GetActorLocation() - At).GetSafeNormal2D() * 90.f : FVector::ZeroVector;
			Pickup->InitDroppedItem(Ore, false, Toss + FVector(0.f, 0.f, 130.f));
		}
	}

	FString Text = FString::Printf(TEXT("Dilim açıldı! Tavan %d saniye dayanır: direkleri ve kirişi tak!"), FMath::RoundToInt(Seconds));
	if (Iron == 0)
	{
		Text += bFresh ? TEXT(" (Bu damar boş)") : TEXT(" (Çöküntünün cevheri zaten alınmıştı)");
	}
	TellPlayer(Miner, Text, ENotifySeverity::Warning);

	if (FMath::FRand() < Set.RatChancePerSlice && CountCreatures() < Set.MaxCreatures)
	{
		SpawnCreature(EMineCreatureType::Rat, ToLocal(T, FMath::FRandRange(-60.f, 60.f), FaceV(T) - 70.f, AMineCreature::HalfHeightOf(EMineCreatureType::Rat) + 8.f), TunnelSides[T] > 0.f ? -90.f : 90.f);
		TellPlayer(Miner, TEXT("Duvarın arkasından bir TÜNEL FARESİ fırladı!"), ENotifySeverity::Danger);
	}
}

void ATunnelMine::Collapse(int32 T)
{
	FTunnelState& S = Tunnels[T];
	const float FromV = FaceV(T) - SliceCm;
	const FTransform& Xf = GetActorTransform();
	const FVector Middle = Xf.TransformPosition(ToLocal(T, 0.f, FromV + 0.5f * SliceCm, 130.f));
	Multicast_FX(Middle, 4);

	auto Buried = [&](const AActor* A)
	{
		return GetTunnelAt(A->GetActorLocation()) == T && Xf.InverseTransformPosition(A->GetActorLocation()).Y * TunnelSides[T] > FromV - 20.f;
	};
	int32 Slot = 0;
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		ACH_Prisoner* P = *It;
		if (Buried(P))
		{
			// Thrown out in front of the fallen rock, next to each other
			const float U = (Slot % 3 - 1) * 85.f;
			const FVector Out = Xf.TransformPosition(ToLocal(T, U, FromV - 110.f - 80.f * (Slot / 3), 110.f));
			++Slot;
			P->TeleportTo(Out, P->GetActorRotation(), false, true);
			P->ApplyTaserStun(1.5f);
			TellPlayer(P, TEXT("TAVAN ÇÖKTÜ! Desteksiz dilimde çok kaldın!"), ENotifySeverity::Danger);
		}
	}
	for (TActorIterator<AMineCreature> It(GetWorld()); It; ++It)
	{
		if (!It->IsDead() && Buried(*It))
		{
			It->Crush();
		}
	}

	S.Open -= 1;
	S.Support = AllPieces;
	S.CollapseAt = 0.f;
	S.CrackleFrom = 0.f;
	S.Dig.Init(0, FaceW * FaceH);
	PlaceCrack(T);
	Changed();
}

void ATunnelMine::ServerStep()
{
	if (Tunnels.Num() != NumTunnels)
	{
		return;
	}
	++StepCount;
	const float Time = Now();
	for (int32 T = 0; T < NumTunnels; ++T)
	{
		const FTunnelState& S = Tunnels[T];
		if (S.CollapseAt <= 0.f)
		{
			continue;
		}
		const float Left = S.CollapseAt - Time;
		if (Left <= 0.f)
		{
			Collapse(T);
			continue;
		}
		if (StepCount % 4 == 0)
		{
			for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
			{
				APC_PrisonerController* PC = Cast<APC_PrisonerController>(It->GetController());
				if (!PC || GetTunnelAt(It->GetActorLocation()) != T)
				{
					continue;
				}
				if (Left <= 3.5f)
				{
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("KAÇ! TAVAN ÇÖKÜYOR!")), ENotifySeverity::Danger);
				}
				PC->Client_ShowWorkProgress(FText::FromString(FString::Printf(TEXT("TAVAN DAYANIYOR: %d SN"), FMath::CeilToInt(Left))), FMath::Clamp(Left / FMath::Max(1.f, S.CollapseAt - S.CrackleFrom), 0.f, 1.f));
			}
		}
	}

	const FTunnelMineRow& Set = Settings();
	if (Set.RatEverySeconds > 0.f && Time >= NextRatAt)
	{
		NextRatAt = Time + Set.RatEverySeconds * FMath::FRandRange(0.8f, 1.3f);
		if (CountCreatures() < Set.MaxCreatures)
		{
			const float End = FMath::RandBool() ? 1.f : -1.f;
			SpawnCreature(EMineCreatureType::Rat, FVector(End * (GalleryHalfLength - 60.f), FMath::FRandRange(-120.f, 120.f), AMineCreature::HalfHeightOf(EMineCreatureType::Rat) + 8.f), End > 0.f ? 180.f : 0.f);
		}
	}
}

int32 ATunnelMine::CountCreatures() const
{
	int32 Count = 0;
	for (TActorIterator<AMineCreature> It(GetWorld()); It; ++It)
	{
		Count += It->IsDead() ? 0 : 1;
	}
	return Count;
}

AMineCreature* ATunnelMine::SpawnCreature(EMineCreatureType Type, const FVector& LocalLoc, float Yaw)
{
	const FTransform At(GetActorRotation() + FRotator(0.f, Yaw, 0.f), GetActorTransform().TransformPosition(LocalLoc));
	AMineCreature* Creature = GetWorld()->SpawnActorDeferred<AMineCreature>(AMineCreature::StaticClass(), At, this, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (Creature)
	{
		Creature->Setup(Type, this);
		Creature->FinishSpawning(At);
	}
	return Creature;
}

void ATunnelMine::SpawnStartCreatures()
{
	for (TActorIterator<AMineCreature> It(GetWorld()); It; ++It)
	{
		It->Destroy();
	}
	const FTunnelMineRow& Set = Settings();

	auto Shuffle = [](TArray<FVector2D>& Spots)
	{
		for (int32 i = Spots.Num() - 1; i > 0; --i)
		{
			Spots.Swap(i, FMath::RandRange(0, i));
		}
	};
	// Between the gallery's frames and over the tunnels' mouths; the claws reach the rock
	TArray<FVector2D> BatSpots = { {-2200.f, 60.f}, {-1600.f, -70.f}, {-1230.f, 40.f}, {-820.f, 330.f}, {800.f, -60.f}, {1290.f, 340.f}, {1500.f, -330.f}, {2050.f, 50.f} };
	Shuffle(BatSpots);
	for (int32 i = 0; i < FMath::Min(Set.StartBats, BatSpots.Num()); ++i)
	{
		float Z = 200.f;
		while (Z < 460.f && RockAt(FVector(BatSpots[i], Z)) < 0.f)
		{
			Z += 3.f;
		}
		SpawnCreature(EMineCreatureType::Bat, FVector(BatSpots[i], Z - 22.f), FMath::FRandRange(0.f, 360.f));
	}
	TArray<FVector2D> CrabSpots = { {-2300.f, 150.f}, {-1980.f, -160.f}, {-1330.f, 165.f}, {-1290.f, -420.f}, {-720.f, 440.f}, {880.f, 165.f}, {1410.f, -430.f}, {2080.f, -155.f} };
	Shuffle(CrabSpots);
	for (int32 i = 0; i < FMath::Min(Set.StartCrabs, CrabSpots.Num()); ++i)
	{
		SpawnCreature(EMineCreatureType::Crab, FVector(CrabSpots[i], AMineCreature::HalfHeightOf(EMineCreatureType::Crab) + 6.f), FMath::FRandRange(0.f, 360.f));
	}
}

// =====================================================================================================================
// [E]
// =====================================================================================================================

FText ATunnelMine::GetDynamicInteractPrompt(const UPrimitiveComponent* HitComp) const
{
	if (!HitComp)
	{
		return FText::GetEmpty();
	}
	if (HitComp == CageMesh)
	{
		return FText::FromString(TEXT("[E] Yeni Sefer (tüneller karışır)"));
	}
	const int32 Ghost = Ghosts.IndexOfByPredicate([HitComp](const TObjectPtr<UStaticMeshComponent>& G) { return G.Get() == HitComp; });
	if (Ghost != INDEX_NONE)
	{
		const int32 Wood = Settings().WoodPerPiece;
		const FString Cost = Wood > 0 ? FString::Printf(TEXT(" (%d Odun)"), Wood) : FString();
		return FText::FromString((Ghost % 3 == 2 ? TEXT("[E] Kirişi Tak") : TEXT("[E] Diregi Dik")) + Cost);
	}
	return FText::GetEmpty();
}

const UPrimitiveComponent* ATunnelMine::TraceAimed(const AController* Interactor) const
{
	const ACH_Prisoner* Prisoner = Interactor ? Cast<ACH_Prisoner>(Interactor->GetPawn()) : nullptr;
	if (!Prisoner || !GetWorld())
	{
		return nullptr;
	}
	FVector Start, End;
	Prisoner->GetInteractionTrace(Start, End);
	FHitResult Hit;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(TunnelMineAim), false, Prisoner);
	GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params);
	return Hit.GetActor() == this ? Hit.GetComponent() : nullptr;
}

ERYHandGesture ATunnelMine::GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const
{
	const UPrimitiveComponent* Part = Hit.GetComponent();
	if (Part && Part == CageMesh)
	{
		return ERYHandGesture::Press;
	}
	return Part && Ghosts.Contains(Part) ? ERYHandGesture::Push : ERYHandGesture::None; // a beam goes in, bare rock
}

void ATunnelMine::Interact_Implementation(AController* Interactor)
{
	// Who: the pawn's own controller (the interaction component's RPC). How far: the server's own trace. How often: LastUse.
	if (!HasAuthority() || Tunnels.Num() != NumTunnels)
	{
		return;
	}
	const UPrimitiveComponent* Aimed = TraceAimed(Interactor);
	const bool bCage = Aimed && Aimed == CageMesh;
	const int32 Ghost = Ghosts.IndexOfByPredicate([Aimed](const TObjectPtr<UStaticMeshComponent>& G) { return Aimed && G.Get() == Aimed; });
	if (!bCage && Ghost == INDEX_NONE)
	{
		return;
	}
	const double Time = GetWorld()->GetTimeSeconds();
	double& Last = LastUse.FindOrAdd(Interactor, -100.0);
	if (Time - Last < 0.7)
	{
		return;
	}
	Last = Time;

	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	if (!bCage)
	{
		InstallPiece(Ghost / 3, Ghost % 3, PC);
		return;
	}
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		if (GetTunnelAt(It->GetActorLocation()) != INDEX_NONE)
		{
			if (PC)
			{
				PC->Client_ShowStatusMessage(FText::FromString(TEXT("Tünelde hâlâ biri var! Önce herkes galeriye çıksın.")), ENotifySeverity::Warning);
			}
			return;
		}
	}
	if (Time < NextTripAt)
	{
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Asansör daha yeni geldi. %d sn bekle."), FMath::CeilToInt(NextTripAt - Time))), ENotifySeverity::Info);
		}
		return;
	}
	if (ConfirmBy.Get() != Interactor || Time > ConfirmUntil)
	{
		ConfirmBy = Interactor;
		ConfirmUntil = Time + 5.0;
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Yeni sefer bütün tünelleri siler! Eminsen tekrar [E] bas.")), ENotifySeverity::Warning);
		}
		return;
	}
	ConfirmBy = nullptr;
	NextTripAt = Time + 30.0;
	Multicast_FX(CageMesh->GetComponentLocation() + FVector(0.f, 0.f, 200.f), 5);
	NewTrip();
	for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
	{
		if (APC_PrisonerController* Each = Cast<APC_PrisonerController>(It->Get()))
		{
			Each->Client_ShowStatusMessage(FText::FromString(TEXT("Yeni sefer! Tüneller karıştı: cevher parlayan duvarı ara.")), ENotifySeverity::Info);
		}
	}
}

void ATunnelMine::InstallPiece(int32 T, int32 Piece, APC_PrisonerController* PC)
{
	FTunnelState& S = Tunnels[T];
	const uint8 Bit = static_cast<uint8>(1 << Piece);
	if ((S.Support & Bit) || (Piece == 2 && (S.Support & 3) != 3))
	{
		return;
	}
	const int32 Wood = Settings().WoodPerPiece;
	ACH_Prisoner* Builder = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	if (Wood > 0)
	{
		UCOMP_PrisonerStash* Stash = Builder ? Builder->GetStashComponent() : nullptr;
		if (!Stash || !Stash->TryConsumeItem(false, FName(TEXT("Wood")), Wood))
		{
			TellPlayer(Builder, FString::Printf(TEXT("Odun yetmiyor! Parça başına %d odun lazım."), Wood), ENotifySeverity::Warning);
			return;
		}
	}
	S.Support |= Bit;
	Multicast_FX(Ghosts[T * 3 + Piece]->GetComponentLocation(), 3);
	if (S.Support == AllPieces)
	{
		S.CollapseAt = 0.f;
		S.CrackleFrom = 0.f;
		const bool bEnd = S.Open > FMath::Clamp(Settings().SlicesPerTunnel, 1, MaxSlices);
		TellPlayer(Builder, bEnd ? TEXT("Tavan sağlam! Tünelin sonuna geldin.") : TEXT("Tavan sağlam! Şimdi ileri kazabilirsin."), ENotifySeverity::Success);
	}
	Changed();
}

// =====================================================================================================================
// Effects (every machine)
// =====================================================================================================================

void ATunnelMine::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!bBuilt || !URYTactileFX::ShowsCosmetics(this) || Tunnels.Num() != NumTunnels || NextDust.Num() != NumTunnels)
	{
		return;
	}
	const float Time = Now();
	const APlayerController* LocalPC = GetWorld()->GetFirstPlayerController();
	ACH_Prisoner* Me = LocalPC ? Cast<ACH_Prisoner>(LocalPC->GetPawn()) : nullptr;
	for (int32 T = 0; T < NumTunnels; ++T)
	{
		const FTunnelState& S = Tunnels[T];
		if (S.CollapseAt <= 0.f || !Me)
		{
			continue;
		}
		const float Left = FMath::Max(0.f, S.CollapseAt - Time);
		const float Strain = 1.f - FMath::Clamp(Left / FMath::Max(1.f, S.CollapseAt - S.CrackleFrom), 0.f, 1.f);
		const float SliceV = FaceV(T) - SliceCm;
		const FVector Middle = GetActorTransform().TransformPosition(ToLocal(T, 0.f, SliceV + 0.5f * SliceCm, 150.f));
		const float Distance = FVector::Dist(Me->GetActorLocation(), Middle);
		if (Distance > 2500.f)
		{
			continue;
		}
		// The last ten seconds shake whoever stands under it
		if (Left < 10.f && Distance < 420.f)
		{
			URYTactileFX::CameraTremor(Me, FMath::GetMappedRangeValueClamped(FVector2D(10.f, 0.f), FVector2D(0.08f, 0.55f), Left));
		}
		if (Time >= NextDust[T])
		{
			NextDust[T] = Time + FMath::Lerp(3.2f, 0.28f, FMath::Pow(Strain, 1.4f)) * FMath::FRandRange(0.7f, 1.3f);
			const FVector Ceiling = GetActorTransform().TransformPosition(ToLocal(T, FMath::FRandRange(-120.f, 120.f), SliceV + FMath::FRandRange(40.f, SliceCm - 40.f), TunnelHeight - 22.f));
			FRYBurstParams Dust = FRYBurstParams::Dust(FLinearColor(0.42f, 0.31f, 0.19f), FMath::RoundToInt(FMath::Lerp(4.f, 11.f, Strain)));
			URYTactileFX::Burst(this, Ceiling, FVector::DownVector, Dust);
			if (Strain > 0.35f)
			{
				ARYRockChips::Spawn(this, Ceiling, RockMaterial, 4);
			}
			const bool bCreak = FMath::FRand() < 0.5f;
			URYTactileFX::Sound(this, nullptr, bCreak ? ERYProcSfx::Strain : ERYProcSfx::Crack, Ceiling, FMath::Lerp(0.35f, 1.f, Strain), FMath::FRandRange(0.65f, 0.95f));
		}
	}
}

void ATunnelMine::Multicast_FX_Implementation(FVector_NetQuantize Loc, uint8 Kind)
{
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	const FLinearColor Dirt(0.42f, 0.31f, 0.19f);
	switch (Kind)
	{
	case 0:
		ARYRockChips::Spawn(this, Loc, RockMaterial, 6);
		UGameplayStatics::PlaySoundAtLocation(this, PickSound, Loc, 1.f, FMath::FRandRange(0.9f, 1.12f));
		break;
	case 1:
		ARYRockChips::Spawn(this, Loc, RockMaterial, 12);
		URYTactileFX::Burst(this, Loc, FVector::UpVector, FRYBurstParams::Sparks(12));
		URYTactileFX::Puff(this, Loc, FVector::UpVector, Dirt, 1.2f);
		UGameplayStatics::PlaySoundAtLocation(this, PickSound, Loc, 1.f, FMath::FRandRange(0.72f, 0.82f));
		UGameplayStatics::PlaySoundAtLocation(this, BreakSound, Loc, 0.55f, FMath::FRandRange(1.15f, 1.3f));
		URYTactileFX::ShakeNearby(this, Loc, 350.f, 0.35f);
		break;
	case 2:
	case 4:
		for (int32 i = 0; i < (Kind == 4 ? 6 : 3); ++i)
		{
			const FVector At = Loc + FMath::VRand() * 110.f;
			ARYRockChips::Spawn(this, At, RockMaterial, 12);
			URYTactileFX::Puff(this, At, FVector::UpVector, Dirt, Kind == 4 ? 2.6f : 1.7f);
		}
		UGameplayStatics::PlaySoundAtLocation(this, BreakSound, Loc, Kind == 4 ? 1.5f : 1.f, Kind == 4 ? 0.62f : 0.9f);
		URYTactileFX::ShakeNearby(this, Loc, Kind == 4 ? 1800.f : 800.f, Kind == 4 ? 1.f : 0.5f);
		break;
	case 3:
		UGameplayStatics::PlaySoundAtLocation(this, HammerSound, Loc, 1.f, FMath::FRandRange(0.94f, 1.08f));
		URYTactileFX::Puff(this, Loc, FVector::UpVector, Dirt, 0.7f);
		break;
	default:
		UGameplayStatics::PlaySoundAtLocation(this, BellSound, Loc);
		break;
	}
}

// =====================================================================================================================
// Pictures
// =====================================================================================================================

void ATunnelMine::Debug_BuildForEditorPicture()
{
	if (GetWorld() && !GetWorld()->IsGameWorld())
	{
		FMath::RandInit(41);
		NewTrip();
		BuildAll();
	}
}

void ATunnelMine::Debug_SetTunnel(int32 T, int32 OpenSlices, int32 SupportMask, float DugFraction, int32 Richness)
{
	if (!GetWorld() || GetWorld()->IsGameWorld() || !Tunnels.IsValidIndex(T))
	{
		return;
	}
	FTunnelState& S = Tunnels[T];
	S.Open = static_cast<uint8>(FMath::Clamp(OpenSlices, 1, MaxSlices + 1));
	S.Support = static_cast<uint8>(SupportMask & AllPieces);
	S.Richness = static_cast<uint8>(FMath::Clamp(Richness, 0, 2));
	for (int32 Y = 0; Y < FaceH; ++Y)
	{
		for (int32 X = 0; X < FaceW; ++X)
		{
			const float Hole = FMath::Exp(-(FMath::Square(X - 2.6f) + FMath::Square(Y - 3.f)) / 4.f);
			S.Dig[Y * FaceW + X] = static_cast<uint8>(FMath::Clamp(DugFraction * Hole, 0.f, 1.f) * 255.f);
		}
	}
	PlaceCrack(T);
	Changed();
}
