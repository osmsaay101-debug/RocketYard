// Rocket Yard - G-150: the racks where a prisoner takes his tools
#include "WorkStations/ToolStand.h"

#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/RYUseKeys.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Player/COMP_PrisonerTools.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"
#include "WorkStations/OddityLocal.h"

namespace ToolStandLocal
{
	/** A tool where the hooks, the cup and the stump of its rack hold it; printed by Tools/Blender/build_tool_stands_g150.py */
	struct FPlace
	{
		int32 Tool;
		FVector At;
		FRotator Turn;
		double Scale;
	};

	struct FRack
	{
		const TCHAR* Mesh;
		/** Half size and middle of what blocks the way and the trace */
		FVector BlockHalf;
		FVector BlockAt;
		TArray<FPlace> Places;
	};

	const FRack& Of(EToolStandKind Kind)
	{
		static const FRack Racks[] = {
			{ TEXT("SM_ToolStand_Mine"), FVector(23.0, 66.0, 93.0), FVector(11.0, 0.0, 93.0),
				{ { UCOMP_PrisonerTools::Pick, FVector(10.4, 29.0, 75.4), FRotator(0.0, 90.0, 0.0), 0.75 }, { UCOMP_PrisonerTools::Lamp, FVector(22.5, -33.0, 105.5), FRotator::ZeroRotator, 0.65 } } },
			{ TEXT("SM_ToolStand_Wood"), FVector(19.0, 47.0, 93.0), FVector(7.0, 0.0, 93.0),
				{ { UCOMP_PrisonerTools::Axe, FVector(10.4, -5.0, 75.4), FRotator(0.0, 90.0, 0.0), 0.75 } } },
			{ TEXT("SM_ToolStand_Shore"), FVector(19.0, 47.0, 93.0), FVector(7.0, 0.0, 93.0),
				{ { UCOMP_PrisonerTools::Rod, FVector(12.0, 10.0, 21.3), FRotator(-2.58, 180.0, 0.0), 0.75 } } } };
		static_assert(UE_ARRAY_COUNT(Racks) == static_cast<int32>(EToolStandKind::Num));
		return Racks[FMath::Min(static_cast<int32>(Kind), static_cast<int32>(EToolStandKind::Num) - 1)];
	}

	/** "Kazma, Kafa feneri" */
	FString Names(uint8 Mask)
	{
		TArray<FString> Out;
		for (int32 Tool = UCOMP_PrisonerTools::Pick; Tool <= UCOMP_PrisonerTools::Lamp; ++Tool)
		{
			if (Mask & (1 << Tool))
			{
				Out.Add(UCOMP_PrisonerTools::GetToolName(Tool));
			}
		}
		return FString::Join(Out, TEXT(", "));
	}

	/** The tools of the mask that he does not own yet */
	uint8 MissingOf(const ACH_Prisoner* Who, uint8 Mask)
	{
		uint8 Out = 0;
		for (int32 Tool = UCOMP_PrisonerTools::Pick; Tool <= UCOMP_PrisonerTools::Lamp; ++Tool)
		{
			if ((Mask & (1 << Tool)) && !Who->GetToolsComponent()->HasTool(Tool))
			{
				Out |= static_cast<uint8>(1 << Tool);
			}
		}
		return Out;
	}
}

AToolStand::AToolStand()
{
	PrimaryActorTick.bCanEverTick = false;
	bReplicates = true;
	SetNetUpdateFrequency(1.f); // it never changes

	Rack = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Rack"));
	SetRootComponent(Rack);
	Rack->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Rack->SetCullDistance(12000.f);
	Block = CreateDefaultSubobject<UBoxComponent>(TEXT("Block"));
	Block->SetupAttachment(Rack);
	Block->SetCollisionProfileName(TEXT("BlockAll"));
	for (int32 i = 0; i < 2; ++i) // pick and headlamp, or rod and reel
	{
		UStaticMeshComponent* Tool = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("Shown%d"), i));
		Tool->SetupAttachment(Rack);
		Tool->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Tool->SetCanEverAffectNavigation(false);
		Tool->SetCullDistance(8000.f);
		Shown.Add(Tool);
	}

	for (int32 i = 0; i < static_cast<int32>(EToolStandKind::Num); ++i)
	{
		const TCHAR* Name = ToolStandLocal::Of(static_cast<EToolStandKind>(i)).Mesh;
		Racks.Add(ConstructorHelpers::FObjectFinder<UStaticMesh>(*FString::Printf(TEXT("/Game/Art/Tools/Stands/%s.%s"), Name, Name)).Object);
	}
	static ConstructorHelpers::FObjectFinder<UDataTable> PlacesFinder(TEXT("/Game/Data/DT_ToolStands.DT_ToolStands"));
	Places = PlacesFinder.Object;

	static ConstructorHelpers::FObjectFinder<USoundBase> IronFinder(TEXT("/Game/Audio/Gym/SFX_Gym_Rack.SFX_Gym_Rack"));
	static ConstructorHelpers::FObjectFinder<USoundBase> RodFinder(TEXT("/Game/Audio/Gym/SFX_Gym_Whoosh.SFX_Gym_Whoosh"));
	TakeSounds = { IronFinder.Object, IronFinder.Object, RodFinder.Object };
	NearSound = CreateDefaultSubobject<USoundAttenuation>(TEXT("NearSound"));
	NearSound->Attenuation.bAttenuate = true;
	NearSound->Attenuation.bSpatialize = true;
	NearSound->Attenuation.AttenuationShapeExtents = FVector(180.f);
	NearSound->Attenuation.FalloffDistance = 1800.f;
}

void AToolStand::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME_CONDITION(AToolStand, Kind, COND_InitialOnly);
}

void AToolStand::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	Dress();
}

void AToolStand::OnRep_Kind() { Dress(); }

void AToolStand::SetKindForTest(EToolStandKind NewKind)
{
	if (GetWorld() && !GetWorld()->IsGameWorld())
	{
		Kind = NewKind;
		Dress();
	}
}

uint8 AToolStand::GetTools() const
{
	uint8 Mask = 0;
	for (const ToolStandLocal::FPlace& Place : ToolStandLocal::Of(Kind).Places)
	{
		Mask |= static_cast<uint8>(1 << Place.Tool);
	}
	return Mask;
}

void AToolStand::Dress()
{
	const ToolStandLocal::FRack& Look = ToolStandLocal::Of(Kind);
	const int32 At = static_cast<int32>(Kind);
	Rack->SetStaticMesh(Racks.IsValidIndex(At) ? Racks[At] : nullptr);
	Block->SetBoxExtent(Look.BlockHalf);
	Block->SetRelativeLocation(Look.BlockAt);
	for (int32 i = 0; i < Shown.Num(); ++i)
	{
		UStaticMesh* Mesh = nullptr;
		if (Look.Places.IsValidIndex(i))
		{
			const ToolStandLocal::FPlace& Place = Look.Places[i];
			Mesh = UCOMP_PrisonerTools::GetToolMesh(Place.Tool, 1);
			Shown[i]->SetRelativeTransform(FTransform(Place.Turn, Place.At, FVector(Place.Scale)));
			Shown[i]->SetCustomPrimitiveDataFloat(0, Place.Tool == UCOMP_PrisonerTools::Lamp ? 1.f : 0.f); // M_Tool_Lens: 1 = dark
		}
		else if (Kind == EToolStandKind::Shore)
		{
			Mesh = UCOMP_PrisonerTools::GetReelMesh(1);
			Shown[i]->SetRelativeTransform(FTransform(UCOMP_PrisonerTools::ReelPlace) * Shown[0]->GetRelativeTransform());
		}
		Shown[i]->SetStaticMesh(Mesh);
	}
}

void AToolStand::Interact_Implementation(AController* Interactor)
{
	// Who: the controller's own prisoner, on his feet, for himself. How far: the server measures (Reach). How often: every UseEvery seconds;
	// a second time gives him nothing more.
	ACH_Prisoner* Who = Interactor ? Cast<ACH_Prisoner>(Interactor->GetPawn()) : nullptr;
	if (!HasAuthority() || !Who || Who->IsTased() || Who->IsGettingUp() || Who->IsSeated() || Who->IsAdminSpectating()
		|| FVector::Dist(Who->GetActorLocation(), GetActorLocation()) > Reach)
	{
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	double& Last = LastUse.FindOrAdd(Interactor, -100.0);
	const uint8 New = ToolStandLocal::MissingOf(Who, GetTools());
	if (Now - Last < UseEvery || New == 0)
	{
		return;
	}
	Last = Now;
	UCOMP_PrisonerTools* Tools = Who->GetToolsComponent();
	Tools->GiveTools(New);

	const bool bHandsFree = OddLocal::HandsFree(Who) && Who->GetCarryComponent()->WhatIsInHands() == ERYInHands::Nothing;
	TArray<FString> Lines;
	for (int32 Tool = UCOMP_PrisonerTools::Pick; Tool <= UCOMP_PrisonerTools::Lamp; ++Tool)
	{
		if (New & (1 << Tool))
		{
			if (bHandsFree && Tool != UCOMP_PrisonerTools::Lamp)
			{
				Tools->Server_EquipToolSlot(Tool + 1);
			}
			Lines.Add(FString::Printf(TEXT("%s alindi  %s"), UCOMP_PrisonerTools::GetToolName(Tool), UCOMP_PrisonerTools::GetToolKey(Tool)));
		}
	}
	OddLocal::Tell(Who, FString::Join(Lines, TEXT("   -   ")), ENotifySeverity::Success);
	Multicast_Taken();
}

void AToolStand::Multicast_Taken_Implementation()
{
	const int32 At = static_cast<int32>(Kind);
	if (GetNetMode() != NM_DedicatedServer && TakeSounds.IsValidIndex(At) && TakeSounds[At])
	{
		UGameplayStatics::PlaySoundAtLocation(this, TakeSounds[At], Block->GetComponentLocation(), 0.5f, FMath::FRandRange(0.96f, 1.06f), 0.f, NearSound);
	}
}

FText AToolStand::GetInteractPrompt_Implementation() const
{
	const APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
	const ACH_Prisoner* Me = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	const uint8 Missing = Me ? ToolStandLocal::MissingOf(Me, GetTools()) : GetTools();
	if (Missing == 0)
	{
		return FText::FromString(TEXT("SENDE VAR: ") + ToolStandLocal::Names(GetTools()).ToUpper());
	}
	return RYUseKeys::Line(ERYUse::Take, TEXT("AL: ") + ToolStandLocal::Names(Missing).ToUpper());
}

uint8 AToolStand::OfferedIn(const UWorld* World)
{
	uint8 Mask = 0;
	if (World)
	{
		for (TActorIterator<AToolStand> It(World); It; ++It)
		{
			Mask |= It->GetTools();
		}
	}
	return Mask;
}

bool AToolStand::IsNearStandOf(const AActor* Who, int32 ToolIndex)
{
	if (const UWorld* World = Who ? Who->GetWorld() : nullptr)
	{
		for (TActorIterator<AToolStand> It(World); It; ++It)
		{
			if ((It->GetTools() & (1 << ToolIndex)) && FVector::Dist2D(It->GetActorLocation(), Who->GetActorLocation()) < It->WorkRange)
			{
				return true;
			}
		}
	}
	return false;
}

void AToolStand::SpawnAll(UWorld* World)
{
	const UDataTable* Table = GetDefault<AToolStand>()->Places;
	if (!World || !Table || Table->GetRowStruct() != FToolStandRow::StaticStruct())
	{
		UE_LOG(LogTemp, Error, TEXT("[G-150] no DT_ToolStands: everybody has all tools from the start"));
		return;
	}
	Table->ForeachRow<FToolStandRow>(TEXT("ToolStand"), [World](const FName& Name, const FToolStandRow& Row)
	{
		const FTransform At(FRotator(0.f, Row.Yaw, 0.f), Row.Location);
		if (AToolStand* Stand = World->SpawnActorDeferred<AToolStand>(AToolStand::StaticClass(), At, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn))
		{
			Stand->Kind = Row.Kind;
			Stand->FinishSpawning(At);
			UE_LOG(LogTemp, Log, TEXT("[G-150] tool stand %s (%s) at %s yaw %.0f"), *Name.ToString(), *ToolStandLocal::Names(Stand->GetTools()), *Row.Location.ToString(), Row.Yaw);
		}
	});
	for (TActorIterator<ACH_Prisoner> It(World); It; ++It)
	{
		It->GetToolsComponent()->RefreshOwnedTools(); // the host is there before the stands
	}
}
