#include "Cave/CaveCarvableWall.h"
#include "Cave/CaveAbsurdPropActor.h"
#include "Cave/CaveEmbeddedFindActor.h"
#include "Cave/CaveMinecart.h"
#include "Cave/CaveNoiseManager.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/World.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_PrisonerTools.h"
#include "ProceduralMeshComponent.h"

ACaveCarvableWall::ACaveCarvableWall()
{
	bReplicates = true;

	WallMesh = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("WallMesh"));
	RootComponent = WallMesh;
	WallMesh->bUseComplexAsSimpleCollision = true;
	WallMesh->SetCollisionProfileName(TEXT("BlockAll"));
}

void ACaveCarvableWall::BeginPlay()
{
	Super::BeginPlay();

	BuildBaseSurface();
	ApplyWallMaterial();

	// Apply any replicated carves for late joiners
	for (const FCaveCarveStamp& Stamp : ReplicatedCarves)
	{
		bool bDummyBedrock = false;
		float DummyMax = 0.f;
		ApplyStampToDepths(Stamp, bDummyBedrock, DummyMax);
	}
	AppliedStampCount = ReplicatedCarves.Num();

	if (bPassageBrokenThrough)
	{
		OnRep_PassageOpened();
	}
	else
	{
		RebuildMeshSection();
		if (!bIsSecretPassageWall)
		{
			BuildBedrockBackingSection();
		}
	}

	if (HasAuthority() && !bIsSecretPassageWall && EmbeddedFindCount > 0)
	{
		SpawnEmbeddedFindsServer();
	}
}

void ACaveCarvableWall::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ACaveCarvableWall, ReplicatedCarves);
	DOREPLIFETIME(ACaveCarvableWall, bPassageBrokenThrough);
}

void ACaveCarvableWall::ApplyWallMaterial()
{
	if (!WallMesh)
	{
		return;
	}

	// Use the 2K CC0 photogrammetry PBR Cave Rock material shared with the entire cavern shell
	UMaterialInterface* RockMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Art/Cave/Materials/M_Cave_PBRRock.M_Cave_PBRRock"));
	if (!RockMat)
	{
		RockMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Art/DormIsland/Materials/M_Nature_CliffRock.M_Nature_CliffRock"));
	}
	if (!RockMat)
	{
		RockMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Art/Materials/M_Rock_Tex.M_Rock_Tex"));
	}
	if (RockMat)
	{
		WallMesh->SetMaterial(0, RockMat);
	}

	// Dark 2K volcanic basalt PBR material for the unbreakable Bedrock backing layer (Section 1)
	if (!bIsSecretPassageWall)
	{
		UMaterialInterface* BedrockMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Art/Cave/Materials/M_Cave_PBRBedrock.M_Cave_PBRBedrock"));
		if (!BedrockMat)
		{
			BedrockMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Art/Materials/M_Cave_Bedrock.M_Cave_Bedrock"));
		}
		if (BedrockMat)
		{
			WallMesh->SetMaterial(1, BedrockMat);
		}
	}
}

void ACaveCarvableWall::BuildBedrockBackingSection()
{
	if (!WallMesh || bIsSecretPassageWall)
	{
		return;
	}

	// Solid dark basalt Bedrock face right at the carve depth limit (-MaxCarveDepth + 6cm)
	// As the player carves all the way to MaxCarveDepth, the cavern rock opens onto this dark unbreakable Bedrock layer!
	const float BackX = -MaxCarveDepth + 6.f;
	const int32 BSegY = 16;
	const int32 BSegZ = 6;
	const int32 NumY = BSegY + 1;
	const int32 NumZ = BSegZ + 1;

	TArray<FVector> BVerts;
	TArray<int32> BTris;
	TArray<FVector> BNorms;
	TArray<FVector2D> BUVs;
	TArray<FLinearColor> BColors;
	BVerts.Reserve(NumY * NumZ);
	BNorms.Init(FVector(1.f, 0.f, 0.f), NumY * NumZ);
	BUVs.Reserve(NumY * NumZ);
	BColors.Init(FLinearColor(0.18f, 0.18f, 0.20f, 1.f), NumY * NumZ);

	for (int32 iz = 0; iz < NumZ; ++iz)
	{
		const float V = static_cast<float>(iz) / static_cast<float>(BSegZ);
		const float Z = V * WallHeight;
		for (int32 iy = 0; iy < NumY; ++iy)
		{
			const float U = static_cast<float>(iy) / static_cast<float>(BSegY);
			const float Y = (U - 0.5f) * WallWidth;
			const float Crag = 10.f * FMath::Sin(U * 17.f + V * 9.f);
			BVerts.Add(FVector(BackX + Crag, Y, Z));
			BUVs.Add(FVector2D(Y / 260.f, Z / 260.f));
		}
	}

	BTris.Reserve(BSegY * BSegZ * 6);
	for (int32 iz = 0; iz < BSegZ; ++iz)
	{
		for (int32 iy = 0; iy < BSegY; ++iy)
		{
			const int32 I00 = iz * NumY + iy;
			const int32 I10 = I00 + 1;
			const int32 I01 = I00 + NumY;
			const int32 I11 = I01 + 1;
			BTris.Add(I00);
			BTris.Add(I01);
			BTris.Add(I11);
			BTris.Add(I00);
			BTris.Add(I11);
			BTris.Add(I10);
		}
	}

	TArray<FProcMeshTangent> EmptyTangents;
	WallMesh->CreateMeshSection_LinearColor(1, BVerts, BTris, BNorms, BUVs, BColors, EmptyTangents, true);
	ApplyWallMaterial();
}

void ACaveCarvableWall::BuildBaseSurface()
{
	const int32 NumY = SegsY + 1;
	const int32 NumZ = SegsZ + 1;
	const int32 TotalVerts = NumY * NumZ;

	VertexDepths.Init(0.f, TotalVerts);
	BaseRelief.SetNum(TotalVerts);
	Vertices.SetNum(TotalVerts);
	Normals.Init(FVector(1.f, 0.f, 0.f), TotalVerts);
	UVs.SetNum(TotalVerts);
	VertexColors.Init(FLinearColor::White, TotalVerts);

	// Craggy, organic subterranean cave wall relief (dramatic rock spurs, overhangs, and natural floor skirt — NEVER flat!)
	const float SeedPhase = static_cast<float>(LayoutSeed % 1000) * 0.17f;
	for (int32 iz = 0; iz < NumZ; ++iz)
	{
		const float V = static_cast<float>(iz) / static_cast<float>(SegsZ);
		const float Z = V * WallHeight;
		for (int32 iy = 0; iy < NumY; ++iy)
		{
			const float U = static_cast<float>(iy) / static_cast<float>(SegsY);
			const float Y = (U - 0.5f) * WallWidth;
			const int32 Idx = iz * NumY + iy;

			// Gently tuck only the far left/right buttress seams & top ceiling seam
			const float SideFade = (iy == 0 || iy == SegsY) ? 0.f : FMath::Min(1.f, FMath::Min(U * 14.f, (1.f - U) * 14.f));
			const float TopFade = (iz == SegsZ) ? 0.f : FMath::Min(1.f, (1.f - V) * 8.f);

			// Macro cavern undulation (natural rock spurs & recessed alcoves along the wall)
			const float MacroSpur = 58.f * FMath::Sin(Y * 0.0042f + SeedPhase)
				+ 34.f * FMath::Cos(Y * 0.0095f - Z * 0.006f + SeedPhase * 1.3f);

			// Sharp ridge noise for rocky facets & horizontal sedimentary strata ledges
			const float Ridge = 32.f * (1.f - 2.f * FMath::Abs(FMath::Sin(Y * 0.0078f + Z * 0.014f + SeedPhase * 0.6f)));
			const float Strata = 16.f * FMath::Sin(Z * 0.036f + FMath::Sin(Y * 0.005f) * 2.2f);
			const float FineCrag = 11.f * FMath::Sin(Y * 0.023f - Z * 0.029f + SeedPhase * 2.1f);

			// Natural cave base skirt at floor (V < 0.25) + upper rock overhang curving toward vaulted ceiling (V > 0.65)
			const float BaseSkirt = 34.f * FMath::Pow(FMath::Max(0.f, 1.f - V * 4.0f), 1.6f);
			const float UpperOverhang = 42.f * FMath::Sin(FMath::Clamp((V - 0.55f) / 0.45f, 0.f, 1.f) * PI);

			BaseRelief[Idx] = (MacroSpur + Ridge + Strata + FineCrag + BaseSkirt + UpperOverhang) * SideFade * TopFade;
			UVs[Idx] = FVector2D(Y / 240.f, Z / 240.f);
		}
	}

	Triangles.Reset(SegsY * SegsZ * 6);
	for (int32 iz = 0; iz < SegsZ; ++iz)
	{
		for (int32 iy = 0; iy < SegsY; ++iy)
		{
			const int32 I00 = iz * NumY + iy;
			const int32 I10 = I00 + 1;
			const int32 I01 = I00 + NumY;
			const int32 I11 = I01 + 1;

			// Outward-facing toward local +X
			Triangles.Add(I00);
			Triangles.Add(I01);
			Triangles.Add(I11);

			Triangles.Add(I00);
			Triangles.Add(I11);
			Triangles.Add(I10);
		}
	}
}

void ACaveCarvableWall::ApplyStampToDepths(const FCaveCarveStamp& Stamp, bool& OutHitBedrock, float& OutMaxLocalDepth)
{
	OutHitBedrock = false;
	OutMaxLocalDepth = 0.f;

	const int32 NumY = SegsY + 1;
	const int32 NumZ = SegsZ + 1;
	const float InvRadius = 1.f / FMath::Max(10.f, Stamp.Radius);

	int32 TouchedCount = 0;
	int32 BedrockCount = 0;

	for (int32 iz = 0; iz < NumZ; ++iz)
	{
		const float V = static_cast<float>(iz) / static_cast<float>(SegsZ);
		const float Z = V * WallHeight;
		for (int32 iy = 0; iy < NumY; ++iy)
		{
			const float U = static_cast<float>(iy) / static_cast<float>(SegsY);
			const float Y = (U - 0.5f) * WallWidth;

			// Pin left/right rock-buttress edges and top ceiling seam; leave floor edge (iz == 0) free so players walk seamlessly into carved tunnels!
			if (iy == 0 || iy == SegsY || iz == SegsZ)
			{
				continue;
			}

			const float Dist2D = FMath::Sqrt(FMath::Square(Y - Stamp.LocalHitPos.Y) + FMath::Square(Z - Stamp.LocalHitPos.Z));
			if (Dist2D >= Stamp.Radius)
			{
				continue;
			}

			const int32 Idx = iz * NumY + iy;
			TouchedCount++;

			// Smooth cosine bowl scoop + tiny organic irregularity
			const float T = Dist2D * InvRadius;
			const float Falloff = 0.5f * (1.f + FMath::Cos(T * PI));
			const float OrganicJitter = 0.88f + 0.24f * FMath::Abs(FMath::Sin(Y * 0.09f + Z * 0.11f));
			const float AddDepth = Stamp.Depth * Falloff * OrganicJitter;

			if (VertexDepths[Idx] >= MaxCarveDepth - 1.f)
			{
				BedrockCount++;
			}

			VertexDepths[Idx] = FMath::Min(MaxCarveDepth, VertexDepths[Idx] + AddDepth);
			OutMaxLocalDepth = FMath::Max(OutMaxLocalDepth, VertexDepths[Idx]);
		}
	}

	if (TouchedCount > 0 && BedrockCount >= FMath::Max(1, TouchedCount / 2))
	{
		OutHitBedrock = true;
	}
}

void ACaveCarvableWall::RebuildMeshSection()
{
	if (!WallMesh || bPassageBrokenThrough)
	{
		return;
	}

	const int32 NumY = SegsY + 1;
	const int32 NumZ = SegsZ + 1;

	for (int32 iz = 0; iz < NumZ; ++iz)
	{
		const float V = static_cast<float>(iz) / static_cast<float>(SegsZ);
		const float Z = V * WallHeight;
		for (int32 iy = 0; iy < NumY; ++iy)
		{
			const float U = static_cast<float>(iy) / static_cast<float>(SegsY);
			const float Y = (U - 0.5f) * WallWidth;
			const int32 Idx = iz * NumY + iy;

			const float X = BaseRelief[Idx] - VertexDepths[Idx];
			Vertices[Idx] = FVector(X, Y, Z);

			// Darken vertex color subtly as it gets deeper toward Bedrock for visual depth feedback
			const float DepthFrac = FMath::Clamp(VertexDepths[Idx] / FMath::Max(1.f, MaxCarveDepth), 0.f, 1.f);
			const float Shade = FMath::Lerp(1.0f, 0.35f, DepthFrac);
			VertexColors[Idx] = FLinearColor(Shade, Shade, Shade, 1.f);
		}
	}

	// Recompute smooth vertex normals so carved craters catch lantern light organically
	Normals.Init(FVector::ZeroVector, Vertices.Num());
	for (int32 i = 0; i + 2 < Triangles.Num(); i += 3)
	{
		const int32 A = Triangles[i];
		const int32 B = Triangles[i + 1];
		const int32 C = Triangles[i + 2];
		const FVector FaceN = FVector::CrossProduct(Vertices[C] - Vertices[A], Vertices[B] - Vertices[A]).GetSafeNormal();
		Normals[A] += FaceN;
		Normals[B] += FaceN;
		Normals[C] += FaceN;
	}
	for (FVector& N : Normals)
	{
		N = N.GetSafeNormal();
		if (N.IsNearlyZero())
		{
			N = FVector(1.f, 0.f, 0.f);
		}
	}

	TArray<FProcMeshTangent> EmptyTangents;
	WallMesh->CreateMeshSection_LinearColor(0, Vertices, Triangles, Normals, UVs, VertexColors, EmptyTangents, true);
	ApplyWallMaterial();
}

void ACaveCarvableWall::SpawnEmbeddedFindsServer()
{
	if (!GetWorld())
	{
		return;
	}

	FRandomStream Rng(LayoutSeed + 77);
	for (int32 i = 0; i < EmbeddedFindCount; ++i)
	{
		// Place each ore/prop physically INSIDE the rock wall from shallow (55cm) to deep (82% of MaxCarveDepth)
		const float U = (static_cast<float>(i) + 0.5f) / static_cast<float>(EmbeddedFindCount);
		const float LocalY = (U - 0.5f) * (WallWidth * 0.82f) + Rng.FRandRange(-42.f, 42.f);
		const float LocalZ = Rng.FRandRange(65.f, FMath::Min(230.f, WallHeight * 0.62f));
		const float DepthTier = (static_cast<float>(i % 3) + Rng.FRandRange(0.25f, 0.95f)) / 3.0f;
		const float BuriedDepth = FMath::Lerp(55.f, MaxCarveDepth * 0.82f, FMath::Clamp(DepthTier, 0.f, 1.f));

		const FVector WorldPos = GetActorTransform().TransformPosition(FVector(-BuriedDepth, LocalY, LocalZ));
		FRotator WorldRot = GetActorRotation();
		WorldRot.Pitch += Rng.FRandRange(-22.f, 22.f);
		WorldRot.Roll += Rng.FRandRange(-25.f, 25.f);

		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		if (ACaveEmbeddedFindActor* Find = GetWorld()->SpawnActor<ACaveEmbeddedFindActor>(ACaveEmbeddedFindActor::StaticClass(), WorldPos, WorldRot, Params))
		{
			const float DiamondChance = FMath::Clamp(RareFindBias + (DepthTier * 0.18f), 0.10f, 0.58f);
			const float Roll = Rng.FRand();
			if (Roll < DiamondChance)
			{
				Find->FindKind = ECaveEmbeddedFindKind::DiamondCluster;
			}
			else if (Roll < DiamondChance + 0.24f)
			{
				Find->FindKind = ECaveEmbeddedFindKind::AbsurdProp;
				Find->EmbeddedPropType = static_cast<ECaveAbsurdPropType>(Rng.RandRange(0, 5));
			}
			else if (Roll < DiamondChance + 0.52f)
			{
				Find->FindKind = ECaveEmbeddedFindKind::GoldNugget;
			}
			else
			{
				Find->FindKind = ECaveEmbeddedFindKind::IronOre;
			}
			Find->LinkedNoiseManager = LinkedNoiseManager;
			Find->LinkedMinecart = LinkedMinecart;
		}
	}
}

void ACaveCarvableWall::HandlePickaxeCarve(AController* Interactor, const FVector& WorldImpactPoint, const FVector& WorldImpactNormal)
{
	if (!HasAuthority() || !Interactor || bPassageBrokenThrough)
	{
		return;
	}

	const FVector LocalHit = GetActorTransform().InverseTransformPosition(WorldImpactPoint);

	FCaveCarveStamp Stamp;
	Stamp.LocalHitPos = LocalHit;
	Stamp.Radius = 96.f;
	Stamp.Depth = 48.f;

	bool bHitBedrock = false;
	float MaxDepthReached = 0.f;
	ApplyStampToDepths(Stamp, bHitBedrock, MaxDepthReached);

	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);

	if (bIsSecretPassageWall && MaxDepthReached >= MaxCarveDepth * 0.85f)
	{
		bPassageBrokenThrough = true;
		OnRep_PassageOpened();
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("GİZLİ GEÇİT AÇILDI! Artık Roket Silosuna kalıcı olarak geçebilirsin!")), ENotifySeverity::Success);
		}
		return;
	}

	if (bHitBedrock)
	{
		if (LinkedNoiseManager)
		{
			LinkedNoiseManager->AddNoise(4.f, Interactor);
		}
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("KATMAN KAYASI! Buradan daha derine kazılamaz.")), ENotifySeverity::Warning);
		}
		return;
	}

	ReplicatedCarves.Add(Stamp);
	AppliedStampCount = ReplicatedCarves.Num();
	RebuildMeshSection();

	// Give a small bit of loose stone/ore to minecart as dirt is scooped away
	if (LinkedMinecart && FMath::FRand() < 0.45f)
	{
		LinkedMinecart->AddOre(1);
	}
}

void ACaveCarvableWall::OnRep_CarveStamps()
{
	while (AppliedStampCount < ReplicatedCarves.Num())
	{
		bool bDummy = false;
		float DummyMax = 0.f;
		ApplyStampToDepths(ReplicatedCarves[AppliedStampCount], bDummy, DummyMax);
		AppliedStampCount++;
	}
	RebuildMeshSection();
}

void ACaveCarvableWall::OnRep_PassageOpened()
{
	if (WallMesh && bPassageBrokenThrough)
	{
		WallMesh->SetVisibility(false, true);
		WallMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}
}

void ACaveCarvableWall::Interact_Implementation(AController* Interactor)
{
	if (HasAuthority() && Interactor)
	{
		const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Interactor->GetPawn());
		if (Prisoner && !Prisoner->GetToolsComponent()->RequireTool(UCOMP_PrisonerTools::Pick))
		{
			return; // G-150
		}
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor))
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("[SOL TIK] ile elindeki kazmayla bu toprağı oy! İçinden gömülü eşyalar çıkacak.")));
		}
	}
}

FText ACaveCarvableWall::GetInteractPrompt_Implementation() const
{
	return bIsSecretPassageWall
		? FText::FromString(TEXT("[SOL TIK] Gevşek Toprak Duvarı Kazma ile Oy"))
		: FText::FromString(TEXT("[SOL TIK] Kazma ile Toprağı Oy (Gömülü Cevher Ara)"));
}
