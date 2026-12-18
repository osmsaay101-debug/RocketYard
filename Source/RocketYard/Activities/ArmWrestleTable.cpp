#include "Activities/ArmWrestleTable.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/DockNpc.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/PS_Prisoner.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerState.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	constexpr float FightSeconds = 15.f;
	constexpr float MaxPressesPerSecond = 11.f;  // Faster than this is a macro (F5-09: and the grip gives out long before)
	constexpr float PushPerPress = 0.055f;
	constexpr float PushRateSmoothing = 0.4f;    // seconds: how fast the surge meter follows the presses
	constexpr double JoinCooldown = 1.0;         // one join per controller per second
	constexpr float DrawBalance = 0.02f;         // a timeout this close to even is a draw: both stakes go back

	const TCHAR* SideName(int32 Side)
	{
		return Side == 0 ? TEXT("A") : TEXT("B");
	}

	FString NameOf(const ACH_Prisoner* Prisoner)
	{
		if (Prisoner && Prisoner->GetPlayerState())
		{
			const FString Name = Prisoner->GetPlayerState()->GetPlayerName();
			if (!Name.IsEmpty())
			{
				return Name;
			}
		}
		return TEXT("Rakip");
	}

	UStaticMeshComponent* MakePart(AActor* Owner, USceneComponent* Parent, const FName Name, UStaticMesh* Mesh, bool bBlocks)
	{
		UStaticMeshComponent* M = Owner->CreateDefaultSubobject<UStaticMeshComponent>(Name);
		M->SetupAttachment(Parent);
		if (Mesh)
		{
			M->SetStaticMesh(Mesh);
		}
		if (bBlocks)
		{
			M->SetCollisionProfileName(TEXT("BlockAll"));
		}
		else
		{
			M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			M->SetCanEverAffectNavigation(false);
		}
		return M;
	}

	UTextRenderComponent* MakeLabel(AActor* Owner, USceneComponent* Parent, const FName Name, const TCHAR* Text, float Size)
	{
		UTextRenderComponent* T = Owner->CreateDefaultSubobject<UTextRenderComponent>(Name);
		T->SetupAttachment(Parent);
		T->SetText(FText::FromString(Text));
		T->SetWorldSize(Size);
		T->SetHorizontalAlignment(EHTA_Center);
		T->SetVerticalAlignment(EVRTA_TextCenter);
		T->SetTextRenderColor(FColor::White);
		T->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		return T;
	}

	void SetMeshIf(UStaticMeshComponent* M, UStaticMesh* Slot)
	{
		if (M && Slot && M->GetStaticMesh() != Slot)
		{
			M->SetStaticMesh(Slot);
		}
	}

	void Place(USceneComponent* C, const FVector& Loc, const FVector& SizeCm, const FRotator& Rot = FRotator::ZeroRotator)
	{
		if (C)
		{
			C->SetRelativeLocation(Loc);
			C->SetRelativeRotation(Rot);
			C->SetRelativeScale3D(SizeCm / 100.f);
		}
	}

	void Look(UStaticMeshComponent* M, UMaterialInterface* Slot, const FLinearColor& Color, float Glow = 0.f)
	{
		if (!M)
		{
			return;
		}
		if (Slot)
		{
			M->SetMaterial(0, Slot);
		}
		else
		{
			URYTactileFX::Paint(M, Color, Glow);
		}
	}
}

AArmWrestleTable::AArmWrestleTable()
{
	PrimaryActorTick.bCanEverTick = true;

	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));

	// G-17: the platform is built from engine shapes so it stands with no art at all; the slots swap the meshes
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeFinder(TEXT("/Engine/BasicShapes/Cube.Cube"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CylFinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	UStaticMesh* Cube = CubeFinder.Succeeded() ? CubeFinder.Object : nullptr;
	UStaticMesh* Cyl = CylFinder.Succeeded() ? CylFinder.Object : nullptr;

	PlatformBase = MakePart(this, RootComponent, TEXT("PlatformBase"), Cube, true);
	PlatformMat = MakePart(this, RootComponent, TEXT("PlatformMat"), Cube, false);
	TableFoot = MakePart(this, RootComponent, TEXT("TableFoot"), Cube, false);
	TablePedestal = MakePart(this, RootComponent, TEXT("TablePedestal"), Cyl, true);
	// The table top keeps the old component name so placed copies and the arm visuals still find it
	TableMesh = MakePart(this, RootComponent, TEXT("TableMesh"), Cube, true);
	for (int32 i = 0; i < 4; ++i)
	{
		Trims.Add(MakePart(this, RootComponent, *FString::Printf(TEXT("Trim%d"), i), Cube, false));
		Posts.Add(MakePart(this, RootComponent, *FString::Printf(TEXT("Post%d"), i), Cyl, true));
		Ropes.Add(MakePart(this, RootComponent, *FString::Printf(TEXT("Rope%d"), i), Cube, false));
	}
	for (int32 s = 0; s < 2; ++s)
	{
		FloorPads.Add(MakePart(this, RootComponent, *FString::Printf(TEXT("FloorPad%s"), SideName(s)), Cube, false));
		ElbowPads.Add(MakePart(this, RootComponent, *FString::Printf(TEXT("ElbowPad%s"), SideName(s)), Cube, false));
		GripPegs.Add(MakePart(this, RootComponent, *FString::Printf(TEXT("GripPeg%s"), SideName(s)), Cyl, false));
		FloorLabels.Add(MakeLabel(this, RootComponent, *FString::Printf(TEXT("FloorLabel%s"), SideName(s)), SideName(s), 22.f));
		TableLabels.Add(MakeLabel(this, RootComponent, *FString::Printf(TEXT("TableLabel%s"), SideName(s)), SideName(s), 26.f));
	}

	InteractBox = FDockNpc::CreateInteractBox(this, RootComponent, FVector(0.f, 0.f, 72.f), FVector(110.f, 55.f, 65.f));

	Contestants.Init(nullptr, 2);
	ApplyPlatformLayout();
}

void AArmWrestleTable::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	ApplyPlatformLayout();
}

void AArmWrestleTable::BeginPlay()
{
	Super::BeginPlay();
	if (HasAuthority() && Contestants.Num() != 2)
	{
		Contestants.SetNum(2);
	}
	PaintPlatform(); // the layout is set in the constructor and OnConstruction (no moving components at play)
}

void AArmWrestleTable::ApplyPlatformLayout()
{
	SetMeshIf(PlatformBase, PlatformMesh);
	SetMeshIf(PlatformMat, PlatformMesh);
	SetMeshIf(TableMesh, TableTopMesh);
	for (UStaticMeshComponent* Post : Posts)
	{
		SetMeshIf(Post, PostMesh);
	}

	const float H = FMath::Max(PlatformHalfSize, SideStandDistance + 50.f);
	const float PH = PlatformHeight;
	const float Top = PH + TableHeight;

	// the base reaches 20 cm under the ground so an uneven yard shows no gap
	Place(PlatformBase, FVector(0.f, 0.f, (PH - 20.f) * 0.5f), FVector(2.f * H, 2.f * H, PH + 20.f));
	Place(PlatformMat, FVector(0.f, 0.f, PH + 0.3f), FVector(2.f * (H - 10.f), 2.f * (H - 10.f), 0.6f));
	const FVector TrimLoc[4] = { FVector(-(H - 4.f), 0.f, PH + 0.5f), FVector(H - 4.f, 0.f, PH + 0.5f), FVector(0.f, -(H - 4.f), PH + 0.5f), FVector(0.f, H - 4.f, PH + 0.5f) };
	for (int32 i = 0; i < Trims.Num() && i < 4; ++i)
	{
		Place(Trims[i], TrimLoc[i], i < 2 ? FVector(8.f, 2.f * H, 5.f) : FVector(2.f * H, 8.f, 5.f));
	}
	const float Corner = H - 6.f;
	for (int32 i = 0; i < Posts.Num() && i < 4; ++i)
	{
		const float X = (i & 1) ? Corner : -Corner;
		const float Y = (i & 2) ? Corner : -Corner;
		Place(Posts[i], FVector(X, Y, PH + 50.f), FVector(8.f, 8.f, 100.f));
	}
	for (int32 i = 0; i < Ropes.Num() && i < 4; ++i)
	{
		const float Y = i < 2 ? -Corner : Corner;
		const float Z = PH + ((i & 1) ? 90.f : 55.f);
		Place(Ropes[i], FVector(0.f, Y, Z), FVector(2.f * Corner, 2.5f, 2.5f));
	}

	// a stand-up table: foot plate, steel post, a top long enough for two elbows
	Place(TableFoot, FVector(0.f, 0.f, PH + 2.f), FVector(50.f, 50.f, 4.f));
	Place(TablePedestal, FVector(0.f, 0.f, PH + (TableHeight - 6.f) * 0.5f), FVector(20.f, 20.f, TableHeight - 6.f));
	Place(TableMesh, FVector(0.f, 0.f, Top - 3.f), FVector(60.f, 90.f, 6.f));

	const float ElbowX = ForearmLength * 0.55f;
	for (int32 s = 0; s < 2; ++s)
	{
		const float Sign = s == 0 ? -1.f : 1.f;
		if (FloorPads.IsValidIndex(s))
		{
			Place(FloorPads[s], FVector(Sign * SideStandDistance, 0.f, PH + 0.8f), FVector(64.f, 64.f, 1.f));
		}
		if (ElbowPads.IsValidIndex(s))
		{
			Place(ElbowPads[s], FVector(Sign * ElbowX, 0.f, Top + 1.f), FVector(20.f, 20.f, 2.f));
		}
		if (GripPegs.IsValidIndex(s))
		{
			// the free hand's peg on each player's left (A faces +X: left is -Y; B faces -X: left is +Y)
			Place(GripPegs[s], FVector(Sign * 12.f, s == 0 ? -38.f : 38.f, Top + 8.f), FVector(4.f, 4.f, 16.f));
		}
		// "A" / "B" flat on the floor at the open end, readable from the one stepping in; and on the post
		if (FloorLabels.IsValidIndex(s) && FloorLabels[s])
		{
			FloorLabels[s]->SetRelativeLocation(FVector(Sign * (SideStandDistance + 44.f), 0.f, PH + 1.5f));
			FloorLabels[s]->SetRelativeRotation(FRotator(90.f, s == 0 ? 180.f : 0.f, 0.f));
		}
		if (TableLabels.IsValidIndex(s) && TableLabels[s])
		{
			TableLabels[s]->SetRelativeLocation(FVector(Sign * 11.f, 0.f, PH + 55.f));
			TableLabels[s]->SetRelativeRotation(FRotator(0.f, s == 0 ? 180.f : 0.f, 0.f));
		}
	}
	if (InteractBox)
	{
		InteractBox->SetRelativeLocation(FVector(0.f, 0.f, PH + 60.f));
		InteractBox->SetBoxExtent(FVector(SideStandDistance + 30.f, 55.f, 65.f));
	}
}

void AArmWrestleTable::PaintPlatform()
{
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	Look(PlatformBase, PlatformMaterial, FLinearColor(0.11f, 0.11f, 0.12f));
	Look(PlatformMat, MatMaterial, FLinearColor(0.07f, 0.09f, 0.13f));
	for (UStaticMeshComponent* Trim : Trims)
	{
		Look(Trim, TrimMaterial, FLinearColor(0.95f, 0.72f, 0.08f), 0.25f);
	}
	for (UStaticMeshComponent* Post : Posts)
	{
		Look(Post, TrimMaterial, FLinearColor(0.20f, 0.20f, 0.22f));
	}
	for (UStaticMeshComponent* Rope : Ropes)
	{
		Look(Rope, nullptr, FLinearColor(0.85f, 0.82f, 0.74f));
	}
	Look(TableFoot, TableMaterial, FLinearColor(0.20f, 0.20f, 0.22f));
	Look(TablePedestal, TableMaterial, FLinearColor(0.24f, 0.24f, 0.26f));
	Look(TableMesh, TableMaterial, FLinearColor(0.42f, 0.28f, 0.16f));
	for (int32 s = 0; s < 2; ++s)
	{
		UMaterialInterface* SideMat = s == 0 ? SideAMaterial.Get() : SideBMaterial.Get();
		const FLinearColor Col = s == 0 ? SideAColor : SideBColor;
		if (FloorPads.IsValidIndex(s))
		{
			Look(FloorPads[s], SideMat, Col, 0.3f); // readable in the night yard too
		}
		if (ElbowPads.IsValidIndex(s))
		{
			Look(ElbowPads[s], SideMat, Col);
		}
		if (GripPegs.IsValidIndex(s))
		{
			Look(GripPegs[s], nullptr, FLinearColor(0.6f, 0.6f, 0.62f));
		}
		if (FloorLabels.IsValidIndex(s) && FloorLabels[s])
		{
			FloorLabels[s]->SetTextRenderColor(Col.ToFColor(true));
		}
	}
}

void AArmWrestleTable::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME(AArmWrestleTable, State);
	DOREPLIFETIME(AArmWrestleTable, SecondsLeft);
	DOREPLIFETIME(AArmWrestleTable, Balance);
	DOREPLIFETIME(AArmWrestleTable, Contestants);
	DOREPLIFETIME(AArmWrestleTable, OccupiedMask);
	DOREPLIFETIME(AArmWrestleTable, Grip);
	DOREPLIFETIME(AArmWrestleTable, CrampLeft);
	DOREPLIFETIME(AArmWrestleTable, BraceMask);
	DOREPLIFETIME(AArmWrestleTable, SurgeMask);
	DOREPLIFETIME(AArmWrestleTable, LastWinner);
	DOREPLIFETIME(AArmWrestleTable, LastCounterSide);
	DOREPLIFETIME(AArmWrestleTable, Counters);
}

// ---------------------------------------------------------------------------------------------------------------
// Sides
// ---------------------------------------------------------------------------------------------------------------

int32 AArmWrestleTable::IndexOf(const ACH_Prisoner* Prisoner) const
{
	if (!Prisoner)
	{
		return INDEX_NONE;
	}
	for (int32 i = 0; i < 2; ++i)
	{
		if (Contestants.IsValidIndex(i) && Contestants[i] == Prisoner)
		{
			return i;
		}
	}
	return INDEX_NONE;
}

int32 AArmWrestleTable::GetSideOf(const ACH_Prisoner* Prisoner) const
{
	return IndexOf(Prisoner);
}

ACH_Prisoner* AArmWrestleTable::GetSidePrisoner(int32 Side) const
{
	return Contestants.IsValidIndex(Side) && IsValid(Contestants[Side]) ? Contestants[Side].Get() : nullptr;
}

FVector AArmWrestleTable::SideStandLocal(int32 Side) const
{
	return FVector(Side == 0 ? -SideStandDistance : SideStandDistance, 0.f, PlatformHeight);
}

FVector AArmWrestleTable::GetSideStandLocation(int32 Side) const
{
	return GetActorTransform().TransformPosition(SideStandLocal(Side));
}

float AArmWrestleTable::GetSideFacingYaw(int32 Side) const
{
	return FRotator::NormalizeAxis(GetActorRotation().Yaw + (Side == 0 ? 0.f : 180.f));
}

int32 AArmWrestleTable::PickSide(const ACH_Prisoner* Prisoner) const
{
	const bool bFree[2] = { (OccupiedMask & 1) == 0, (OccupiedMask & 2) == 0 };
	if (!bFree[0] && !bFree[1])
	{
		return INDEX_NONE;
	}
	if (bFree[0] != bFree[1] || !Prisoner)
	{
		return bFree[0] ? 0 : 1;
	}
	const FVector At = Prisoner->GetActorLocation();
	return FVector::DistSquared2D(At, GetSideStandLocation(0)) <= FVector::DistSquared2D(At, GetSideStandLocation(1)) ? 0 : 1;
}

bool AArmWrestleTable::PlaceAtSide(ACH_Prisoner* Prisoner, int32 Side) const
{
	if (!Prisoner)
	{
		return false;
	}
	// stand up first: a crouched joiner would stare into the table post (placed at the standing height)
	if (Prisoner->bIsCrouched)
	{
		Prisoner->UnCrouch();
	}
	const float HalfHeight = Prisoner->GetDefaultHalfHeight();
	const FVector Loc = GetSideStandLocation(Side) + FVector(0.f, 0.f, HalfHeight + 2.f);
	const FRotator Face(0.f, GetSideFacingYaw(Side), 0.f);
	// TeleportTo nudges the capsule out of anything it would sit in; when it finds no free spot (someone stands on
	// the pad) the join is refused rather than forcing two capsules into each other
	if (!Prisoner->TeleportTo(Loc, Face, false, false))
	{
		return false;
	}
	if (UCharacterMovementComponent* Move = Prisoner->GetCharacterMovement())
	{
		Move->StopMovementImmediately();
	}
	// the view is the client's own: the server sets it there too (ClientSetRotation runs locally for the host)
	if (APlayerController* PC = Cast<APlayerController>(Prisoner->GetController()))
	{
		const FRotator View(SideViewPitch, Face.Yaw, 0.f);
		PC->SetControlRotation(View);
		PC->ClientSetRotation(View, true);
	}
	Prisoner->ForceNetUpdate();
	return true;
}

// ---------------------------------------------------------------------------------------------------------------
// Server flow
// ---------------------------------------------------------------------------------------------------------------

float AArmWrestleTable::GetBalanceFor(const ACH_Prisoner* Prisoner) const
{
	return IndexOf(Prisoner) == 1 ? -Balance : Balance;
}

float AArmWrestleTable::GetGripFor(const ACH_Prisoner* Prisoner) const
{
	const int32 Idx = IndexOf(Prisoner);
	return Idx == INDEX_NONE ? 1.f : Grip[Idx];
}

bool AArmWrestleTable::IsCrampedFor(const ACH_Prisoner* Prisoner) const
{
	const int32 Idx = IndexOf(Prisoner);
	return Idx != INDEX_NONE && CrampLeft[Idx] > 0.f;
}

void AArmWrestleTable::Interact_Implementation(AController* Interactor)
{
	// Who: the server only, for the controller's own pawn. How far: CanPlay measures on the server. How often: one
	// join per controller per JoinCooldown, a side holds one prisoner; the stake is only checked here and taken from
	// both when the match starts (TryStartFight), so a player who leaves while waiting has nothing to lose.
	if (!HasAuthority())
	{
		return;
	}
	APC_PrisonerController* Player = Cast<APC_PrisonerController>(Interactor);
	ACH_Prisoner* Prisoner = GetPrisoner(Player);
	if (!Player || !Prisoner)
	{
		return;
	}
	if (!CanPlay(Player))
	{
		Tell(Player, TEXT("Bilek guresi platformuna yaklasmalisin veya sok halindesin."));
		return;
	}
	if (IndexOf(Prisoner) != INDEX_NONE)
	{
		Tell(Player, TEXT("Zaten bilek guresi masasindasin."));
		return;
	}
	if (State == EArmWrestleState::Fight || State == EArmWrestleState::Over)
	{
		Tell(Player, TEXT("Masada mac var, bitmesini bekle."));
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	if (const double* Last = LastJoinTime.Find(Player); Last && Now - *Last < JoinCooldown)
	{
		return;
	}
	// a side whose player is no longer really there (tased, walked off, gone) is freed before anyone joins against
	// it: nobody is paid for a match the other never stood at (no stake is taken before the match starts)
	for (int32 i = 0; i < 2; ++i)
	{
		if ((OccupiedMask & (1 << i)) && !IsSideReady(i))
		{
			LeaveSide(i, TEXT("Platformdan ayrildigin icin bekleme iptal oldu"));
		}
	}
	const int32 Side = PickSide(Prisoner);
	if (Side == INDEX_NONE)
	{
		Tell(Player, TEXT("Iki taraf da dolu."));
		return;
	}
	const UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
	if (!Stash || Stash->PersonalBlackMarketCoins < Stake)
	{
		Tell(Player, FString::Printf(TEXT("Bilek guresi bahsi $%d. Cebinde yok."), Stake));
		return;
	}
	LastJoinTime.Add(Player, Now);
	if (!PlaceAtSide(Prisoner, Side))
	{
		Tell(Player, TEXT("Taraf dolu/engelli: pedin uzerinde biri duruyor."));
		return;
	}
	if (Contestants.Num() != 2)
	{
		Contestants.SetNum(2);
	}
	Contestants[Side] = Prisoner;
	OccupiedMask |= 1 << Side;
	SideController[Side] = Player;
	SidePlayerState[Side] = Player->PlayerState;
	LastLegacyPressTime[Side] = -10.0;
	Prisoner->ReceiveControllerChangedDelegate.AddUniqueDynamic(this, &AArmWrestleTable::OnContestantControllerChanged);

	// G-15: the hands meet on the table in first person; the old screen only without a tactile component
	URYTactileComponent* Tactile = URYTactileComponent::FindFor(Player);
	if (!Tactile || !Tactile->ServerBeginSession(this))
	{
		Player->Client_OpenMiniGame(this);
	}
	if (OccupiedMask != 3 || !TryStartFight())
	{
		if (OccupiedMask != 0)
		{
			State = EArmWrestleState::Waiting;
			SecondsLeft = 0.f;
		}
		if (IndexOf(Prisoner) != INDEX_NONE && State == EArmWrestleState::Waiting)
		{
			Tell(Player, FString::Printf(TEXT("%s tarafindasin. Rakip bekleniyor; $%d bahis mac baslayinca alinir."), SideName(Side), Stake));
		}
	}
	ForceNetUpdate();
}

bool AArmWrestleTable::TryStartFight()
{
	// both stakes go in together, each checked by the server; a side that cannot pay any more is freed and the
	// other keeps waiting
	bool bCanPay[2] = { false, false };
	for (int32 i = 0; i < 2; ++i)
	{
		const ACH_Prisoner* P = GetSidePrisoner(i);
		const UCOMP_PrisonerStash* Stash = P ? P->GetStashComponent() : nullptr;
		bCanPay[i] = Stash && Stash->PersonalBlackMarketCoins >= Stake;
	}
	if (!bCanPay[0] || !bCanPay[1])
	{
		for (int32 i = 0; i < 2; ++i)
		{
			if (!bCanPay[i])
			{
				TellSide(i, FString::Printf(TEXT("Bilek guresi bahsi $%d. Cebinde yok."), Stake), false, true);
				ReleaseSide(i);
			}
		}
		if (OccupiedMask == 0)
		{
			ClearTable();
		}
		return false;
	}
	for (int32 i = 0; i < 2; ++i)
	{
		GetSidePrisoner(i)->GetStashComponent()->SpendPersonalCoins(Stake);
	}
	bStakesIn = true;
	StartFight();
	return true;
}

void AArmWrestleTable::StartFight()
{
	State = EArmWrestleState::Fight;
	SecondsLeft = FightSeconds;
	Balance = 0.f;
	LastWinner = -1;
	BraceMask = 0;
	SurgeMask = 0;
	LocalCounterTime = -10.0;
	for (int32 i = 0; i < 2; ++i)
	{
		PendingPresses[i] = 0.f;
		Grip[i] = 1.f;
		CrampLeft[i] = 0.f;
		PushRate[i] = 0.f;
		SurgeEndTime[i] = -10.0;
		bBracedThroughSurge[i] = false;
		if (ACH_Prisoner* P = GetSidePrisoner(i))
		{
			Tell(Cast<APC_PrisonerController>(P->GetController()),
				FString::Printf(TEXT("Mac basladi! Rakibin: %s"), *NameOf(GetSidePrisoner(1 - i))), ENotifySeverity::Success);
		}
	}

	// The yard guard cannot resist watching
	if (AAI_GuardPatrol* Guard = AAI_GuardPatrol::FindNearest(GetWorld(), GetActorLocation(), 2500.f))
	{
		Guard->DirectToLocation(GetActorLocation() - GetActorRightVector() * 260.f, FightSeconds, GetActorLocation(), EGuardAct::Watch);
	}
}

int32 AArmWrestleTable::SideOfController(const AController* Controller) const
{
	if (!Controller)
	{
		return INDEX_NONE;
	}
	for (int32 i = 0; i < 2; ++i)
	{
		if ((OccupiedMask & (1 << i)) && (SideController[i].Get() == Controller
			|| (Controller->PlayerState && SidePlayerState[i].Get() == Controller->PlayerState)))
		{
			return i;
		}
	}
	return INDEX_NONE;
}

void AArmWrestleTable::TellSide(int32 Idx, const FString& Message, bool bGood, bool bFeedback)
{
	APC_PrisonerController* Player = Cast<APC_PrisonerController>(SideController[Idx].Get());
	if (!Player)
	{
		const ACH_Prisoner* P = GetSidePrisoner(Idx);
		Player = P ? Cast<APC_PrisonerController>(P->GetController()) : nullptr;
	}
	if (!Player)
	{
		return; // gone: the money still lands in their record (PayOut)
	}
	if (bFeedback)
	{
		Player->Client_MiniGameFeedback(Message, bGood, true);
	}
	else
	{
		Tell(Player, Message, bGood ? ENotifySeverity::Success : ENotifySeverity::Info);
	}
}

void AArmWrestleTable::PayOut(int32 Idx, int32 Amount)
{
	if (Amount <= 0 || Idx < 0 || Idx > 1)
	{
		return;
	}
	APlayerState* PS = SidePlayerState[Idx].Get();
	// the pawn still belongs to its player: its stash is the live money
	if (ACH_Prisoner* P = GetSidePrisoner(Idx); P && P->GetPlayerState() && (!PS || P->GetPlayerState() == PS))
	{
		if (UCOMP_PrisonerStash* Stash = P->GetStashComponent())
		{
			Stash->AddPersonalCoins(Amount);
			return;
		}
	}
	APS_Prisoner* RYPS = Cast<APS_Prisoner>(PS);
	if (!RYPS)
	{
		UE_LOG(LogTemp, Warning, TEXT("RY arm wrestle: side %d left with no player state, $%d not paid"), Idx, Amount);
		return;
	}
	if (RYPS->IsRecordPending())
	{
		// the pawn left (CH_Prisoner::UnPossessed captured the stash): the record is what the next pawn and the
		// logout snapshot take, so the money goes there, once
		FRYPrisonerRecord Rec = RYPS->GetRecord();
		Rec.Coins += Amount;
		RYPS->SetPendingRecord(Rec);
	}
	else if (ACH_Prisoner* NewPawn = RYPS->GetPawn<ACH_Prisoner>())
	{
		// already on a new body that took the record
		if (UCOMP_PrisonerStash* Stash = NewPawn->GetStashComponent())
		{
			Stash->AddPersonalCoins(Amount);
		}
	}
	else
	{
		FRYPrisonerRecord Rec = RYPS->BuildRecord(nullptr);
		Rec.Coins += Amount;
		RYPS->SetPendingRecord(Rec);
	}
}

void AArmWrestleTable::ReleaseSide(int32 Idx)
{
	if (Idx < 0 || Idx > 1)
	{
		return;
	}
	ACH_Prisoner* P = Contestants.IsValidIndex(Idx) ? Contestants[Idx].Get() : nullptr;
	if (IsValid(P))
	{
		P->ReceiveControllerChangedDelegate.RemoveDynamic(this, &AArmWrestleTable::OnContestantControllerChanged);
		URYTactileComponent* T = P->GetTactileComponent();
		if (T && T->GetActiveStation() == this)
		{
			T->ServerEndSession(ERYTactileEndReason::Finished);
		}
	}
	if (Contestants.IsValidIndex(Idx))
	{
		Contestants[Idx] = nullptr;
	}
	OccupiedMask &= ~(1 << Idx);
	SideController[Idx].Reset();
	SidePlayerState[Idx].Reset();
	PendingPresses[Idx] = 0.f;
}

void AArmWrestleTable::LeaveSide(int32 Idx, const TCHAR* Why)
{
	if (Idx < 0 || Idx > 1 || !(OccupiedMask & (1 << Idx)))
	{
		return;
	}
	if (State == EArmWrestleState::Fight)
	{
		Finish(1 - Idx, true); // left the match: the stake stays on the table for the opponent
		return;
	}
	if (State == EArmWrestleState::Over)
	{
		return; // paid already; the table clears by itself
	}
	// waiting: nothing was taken yet, only the side is freed
	TellSide(Idx, FString::Printf(TEXT("%s. Bahis alinmamisti."), Why), true, true);
	ReleaseSide(Idx);
	if (OccupiedMask == 0)
	{
		ClearTable();
	}
	ForceNetUpdate();
}

void AArmWrestleTable::OnContestantControllerChanged(APawn* Pawn, AController* OldController, AController* NewController)
{
	if (!HasAuthority())
	{
		return;
	}
	const int32 Idx = IndexOf(Cast<ACH_Prisoner>(Pawn));
	if (Idx != INDEX_NONE && NewController != SideController[Idx].Get())
	{
		LeaveSide(Idx, TEXT("Bedenini biraktin"));
	}
}

void AArmWrestleTable::HandleInput(APC_PrisonerController* Player, int32 Value)
{
	// Who: the side is the server's record for this controller. The old screen's RPC only counts for a player with
	// no tactile component (presses then go one at a time, rate-limited per side); a tactile player presses LMB.
	int32 Idx = IndexOf(GetPrisoner(Player));
	if (Idx == INDEX_NONE)
	{
		Idx = SideOfController(Player);
	}
	if (Idx == INDEX_NONE || State == EArmWrestleState::Over)
	{
		return; // the result is in: nothing changes it
	}
	if (Value < 0)
	{
		LeaveSide(Idx, TEXT("Bilek guresinden kalktin"));
		return;
	}
	if (State != EArmWrestleState::Fight || Value == 0)
	{
		return;
	}
	const ACH_Prisoner* Prisoner = GetSidePrisoner(Idx);
	if (!Prisoner || Prisoner->GetTactileComponent())
	{
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	if (Now - LastLegacyPressTime[Idx] < 1.0 / MaxPressesPerSecond)
	{
		return;
	}
	LastLegacyPressTime[Idx] = Now;
	AddPress(Idx, 1.f);
}

void AArmWrestleTable::AddPress(int32 Idx, float Presses)
{
	if (Idx >= 0 && Idx < 2 && State == EArmWrestleState::Fight)
	{
		PendingPresses[Idx] = FMath::Min(PendingPresses[Idx] + Presses, MaxPressesPerSecond);
	}
}

bool AArmWrestleTable::IsStillSitting(int32 Idx) const
{
	const ACH_Prisoner* Prisoner = GetSidePrisoner(Idx);
	return Prisoner && Prisoner->GetController() == SideController[Idx].Get()
		&& CanPlay(Cast<APC_PrisonerController>(Prisoner->GetController()));
}

bool AArmWrestleTable::IsSideReady(int32 Idx) const
{
	if (!IsStillSitting(Idx))
	{
		return false;
	}
	const ACH_Prisoner* Prisoner = GetSidePrisoner(Idx);
	const URYTactileComponent* T = Prisoner->GetTactileComponent();
	return !T || T->GetActiveStation() == this;
}

void AArmWrestleTable::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	// a new match starts with a clean local HUD memory (no "Karsi hamle!" left over from the last one)
	if (State == EArmWrestleState::Fight && PrevSeenState != EArmWrestleState::Fight)
	{
		LocalCounterTime = -10.0;
	}
	PrevSeenState = State;
	UpdateArmVisuals(DeltaSeconds);
	if (!HasAuthority() || State == EArmWrestleState::Idle)
	{
		return;
	}

	SecondsLeft = FMath::Max(0.f, SecondsLeft - DeltaSeconds);

	if (State == EArmWrestleState::Over)
	{
		if (SecondsLeft <= 0.f)
		{
			ClearTable();
		}
		return;
	}

	if (State == EArmWrestleState::Waiting)
	{
		// no clock: the one on the platform waits for an opponent until they step off (nothing was taken yet)
		for (int32 i = 0; i < 2; ++i)
		{
			if ((OccupiedMask & (1 << i)) && !IsStillSitting(i))
			{
				const ACH_Prisoner* Gone = GetSidePrisoner(i);
				LeaveSide(i, Gone && Gone->IsTased() ? TEXT("Soklandigin icin bekleme iptal oldu") : TEXT("Platformdan uzaklastigin icin bekleme iptal oldu"));
				return;
			}
		}
		if (OccupiedMask == 0)
		{
			ClearTable();
		}
		return;
	}

	const bool bHere0 = IsStillSitting(0);
	const bool bHere1 = IsStillSitting(1);
	if (!bHere0 || !bHere1)
	{
		Finish(bHere0 ? 0 : (bHere1 ? 1 : -1), true);
		return;
	}

	// F5-09: every press spends grip and a tired arm pushes weaker. Run the grip out and the arm cramps and slips
	// back, so hammering the key (or a macro at 20/s) loses to a steady, human pace of about 6-8 presses a second.
	// G-15: who braces (RMB held on their own tactile session)
	uint8 NewBrace = 0;
	for (int32 i = 0; i < 2; ++i)
	{
		const ACH_Prisoner* C = GetSidePrisoner(i);
		const URYTactileComponent* T = C ? C->GetTactileComponent() : nullptr;
		if (T && T->GetActiveStation() == this && T->IsAltHeld())
		{
			NewBrace |= 1 << i;
		}
	}
	BraceMask = NewBrace;

	const float Alpha = 1.f - FMath::Exp(-DeltaSeconds / PushRateSmoothing);
	float Push[2] = { 0.f, 0.f };
	for (int32 i = 0; i < 2; ++i)
	{
		float Presses = FMath::Min(PendingPresses[i], MaxPressesPerSecond * DeltaSeconds);
		PendingPresses[i] -= Presses;
		if (BraceMask & (1 << i))
		{
			// both hands set: no push, and holding on costs grip
			Presses = 0.f;
			Grip[i] -= BraceGripPerSecond * DeltaSeconds;
		}
		if (CrampLeft[i] > 0.f)
		{
			CrampLeft[i] = FMath::Max(0.f, CrampLeft[i] - DeltaSeconds);
			Presses = 0.f;
			PendingPresses[i] = 0.f;
		}
		// G-17: how hard this side is pushing right now (presses a second, smoothed): the surge meter
		PushRate[i] += (Presses / FMath::Max(DeltaSeconds, 0.001f) - PushRate[i]) * Alpha;
		Grip[i] = FMath::Min(1.f, Grip[i] + GripRecoverPerSecond * DeltaSeconds);
		Push[i] = Presses * (MinGripStrength + (1.f - MinGripStrength) * Grip[i]);
		Grip[i] -= Presses * GripCostPerPress;
		if (Grip[i] <= 0.f)
		{
			Grip[i] = 0.f;
			CrampLeft[i] = CrampSeconds;
			Balance += i == 0 ? -CrampSlip : CrampSlip;
			if (ACH_Prisoner* P = GetSidePrisoner(i))
			{
				Tell(Cast<APC_PrisonerController>(P->GetController()), TEXT("KOLUN KRAMP GIRDI! Cok hizli bastin, kolun kaydi. Duzenli bas."));
			}
		}
	}

	// G-17: a side pushing hard is surging; whoever braces through the other's surge may counter right after it
	const double Now = GetWorld()->GetTimeSeconds();
	uint8 NewSurge = 0;
	for (int32 i = 0; i < 2; ++i)
	{
		const int32 Opp = 1 - i;
		const bool bWas = (SurgeMask & (1 << i)) != 0;
		const bool bNow = CrampLeft[i] <= 0.f && PushRate[i] >= (bWas ? SurgeOffRate : SurgeOnRate);
		if (bNow && !bWas)
		{
			bBracedThroughSurge[Opp] = false; // a fresh wave: brace through this one
		}
		if (bNow && (BraceMask & (1 << Opp)))
		{
			bBracedThroughSurge[Opp] = true;
		}
		if (bWas && !bNow)
		{
			SurgeEndTime[i] = Now;
		}
		NewSurge |= bNow ? (1 << i) : 0;
	}
	SurgeMask = NewSurge;

	const float Against0 = (BraceMask & 1) ? BraceFactor : 1.f;
	const float Against1 = (BraceMask & 2) ? BraceFactor : 1.f;
	Balance = FMath::Clamp(Balance + (Push[0] * Against1 - Push[1] * Against0) * PushPerPress, -1.f, 1.f);
	if (FMath::Abs(Balance) >= 1.f)
	{
		Finish(Balance > 0.f ? 0 : 1);
	}
	else if (SecondsLeft <= 0.f)
	{
		Finish(FMath::Abs(Balance) < DrawBalance ? -1 : (Balance > 0.f ? 0 : 1));
	}
}

void AArmWrestleTable::Finish(int32 WinnerIdx, bool bForfeit)
{
	// The result and the payout are the server's: both stakes ($Stake each) went in when the match started. Paid
	// once (the state leaves Fight first, so a leave caused by the clean-up cannot settle again), to the player
	// even when their pawn is already gone (PayOut).
	if (State != EArmWrestleState::Fight)
	{
		return;
	}
	State = EArmWrestleState::Over;
	const bool bPay = bStakesIn;
	bStakesIn = false;
	for (int32 i = 0; i < 2; ++i)
	{
		if (!(OccupiedMask & (1 << i)))
		{
			continue;
		}
		FString Msg;
		bool bGood = false;
		if (WinnerIdx < 0)
		{
			if (bPay)
			{
				PayOut(i, Stake);
			}
			Msg = FString::Printf(TEXT("Berabere! $%d bahsin iade edildi."), Stake);
			bGood = true;
		}
		else if (i == WinnerIdx)
		{
			if (bPay)
			{
				PayOut(i, Stake * 2);
			}
			Msg = bForfeit ? FString::Printf(TEXT("Rakibin masayi birakti, kazandin! +$%d"), Stake * 2)
				: FString::Printf(TEXT("BILEGI BUKTUN! +$%d"), Stake * 2);
			bGood = true;
		}
		else
		{
			Msg = bForfeit ? FString::Printf(TEXT("Masayi biraktin, bahsi rakibin aldi. -$%d"), Stake)
				: FString::Printf(TEXT("%s kazandi. -$%d"), *NameOf(GetSidePrisoner(1 - i)), Stake);
		}
		TellSide(i, Msg, bGood, true);
	}
	LastWinner = static_cast<int8>(FMath::Clamp(WinnerIdx, -1, 1));
	BraceMask = 0;
	SurgeMask = 0;
	if (bForfeit)
	{
		ClearTable();
		return;
	}
	// the pinned hands and "Kazandin!" stay for a moment; then both step back
	SecondsLeft = OverSeconds;
	ForceNetUpdate();
}

void AArmWrestleTable::ClearTable()
{
	// Idle first: the sessions ending below report back (Finished) and must find nothing to settle
	State = EArmWrestleState::Idle;
	bStakesIn = false;
	for (int32 i = 0; i < 2; ++i)
	{
		ReleaseSide(i);
	}
	SecondsLeft = 0.f;
	Balance = 0.f;
	BraceMask = 0;
	SurgeMask = 0;
	OccupiedMask = 0;
	Contestants.Init(nullptr, 2);
	ForceNetUpdate();
}

FText AArmWrestleTable::GetInteractPrompt_Implementation() const
{
	switch (State)
	{
	case EArmWrestleState::Waiting:
		return FText::FromString(FString::Printf(TEXT("[E] Rakip Ol - Bilek Guresi ($%d)"), Stake));
	case EArmWrestleState::Fight:
	case EArmWrestleState::Over:
		return FText::FromString(TEXT("Bilek Guresi Suruyor"));
	default:
		return FText::FromString(FString::Printf(TEXT("[E] Bilek Guresi - Bir Tarafa Gec ($%d)"), Stake));
	}
}

// ---------------------------------------------------------------------------------------------------------------
// G-15: the arms on the table
// ---------------------------------------------------------------------------------------------------------------

bool AArmWrestleTable::IsBracing(const ACH_Prisoner* Prisoner) const
{
	const int32 Idx = IndexOf(Prisoner);
	return Idx != INDEX_NONE && (BraceMask & (1 << Idx)) != 0;
}

bool AArmWrestleTable::IsSurging(const ACH_Prisoner* Prisoner) const
{
	const int32 Idx = IndexOf(Prisoner);
	return Idx != INDEX_NONE && (SurgeMask & (1 << Idx)) != 0;
}

FText AArmWrestleTable::TactileHint() const
{
	return FText::FromString(TEXT("[Sol Tik] duzenli bas: it  |  [Sag Tik] basili: diren (rakip yuklenince)  |  [E] Birak"));
}

void AArmWrestleTable::TactileServerInput(APC_PrisonerController* PC, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	// The tactile component has checked owner, range and rate; the side comes from the server's own record
	if (!HasAuthority() || Action != ERYTactileAction::Press)
	{
		return;
	}
	const ACH_Prisoner* Prisoner = GetPrisoner(PC);
	const int32 Idx = IndexOf(Prisoner);
	if (Idx == INDEX_NONE || State != EArmWrestleState::Fight)
	{
		return; // waiting for the other hand (or the result is in): presses do nothing
	}
	const int32 Opp = 1 - Idx;
	const double Now = GetWorld()->GetTimeSeconds();
	const URYTactileComponent* T = Prisoner->GetTactileComponent();
	const bool bStillBracing = T && T->IsAltHeld();
	if (bBracedThroughSurge[Idx] && !bStillBracing && !(SurgeMask & (1 << Opp)) && Now - SurgeEndTime[Opp] <= CounterWindowSeconds)
	{
		// held on through the opponent's wave and struck as it ended
		bBracedThroughSurge[Idx] = false;
		PendingPresses[Idx] = FMath::Min(PendingPresses[Idx] + CounterPresses, MaxPressesPerSecond);
		LastCounterSide = static_cast<uint8>(Idx);
		++Counters;
		OnRep_Counters();
		Tell(PC, TEXT("KARSI HAMLE! Rakibin yuklenmesini karsilayip bastirdin."), ENotifySeverity::Success);
		return;
	}
	AddPress(Idx, 1.f); // the tactile component already checked owner, range and pace
}

void AArmWrestleTable::TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason)
{
	if (Reason == ERYTactileEndReason::Finished)
	{
		return;
	}
	// got up ([E] / Esc), walked off, was tased or the pawn is going away (then the controller has no pawn any
	// more: the side is found by the controller / player state that took it)
	int32 Idx = IndexOf(GetPrisoner(PC));
	if (Idx == INDEX_NONE)
	{
		Idx = SideOfController(PC);
	}
	if (Idx != INDEX_NONE)
	{
		LeaveSide(Idx, Reason == ERYTactileEndReason::Cancelled ? TEXT("Bilek guresinden kalktin") : TEXT("Masadan ayrildin"));
	}
}

void AArmWrestleTable::EndTactileSessions()
{
	for (int32 i = 0; i < 2; ++i)
	{
		ACH_Prisoner* C = GetSidePrisoner(i);
		URYTactileComponent* T = C ? C->GetTactileComponent() : nullptr;
		if (T && T->GetActiveStation() == this)
		{
			T->ServerEndSession(ERYTactileEndReason::Finished);
		}
	}
}

void AArmWrestleTable::TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	if (Action == ERYTactileAction::Press && Prisoner)
	{
		URYTactileFX::Kick(Prisoner, 0.05f);
	}
}

bool AArmWrestleTable::TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const
{
	// Owning client: replicated table state and this machine's clock only
	const int32 Me = IndexOf(Local);
	const int32 Opp = Me == INDEX_NONE ? INDEX_NONE : 1 - Me;
	Out.Title = INVTEXT("BILEK GURESI");
	const bool bFight = State == EArmWrestleState::Fight;
	const bool bOver = State == EArmWrestleState::Over;
	const bool bOppHere = Opp != INDEX_NONE && (OccupiedMask & (1 << Opp)) != 0;

	if (!bFight && !bOver)
	{
		Out.Subtitle = INVTEXT("Rakip bekleniyor...");
		Out.Status = FText::FromString(FString::Printf(TEXT("%s tarafindasin - bahis $%d, mac baslayinca alinir"), Me == INDEX_NONE ? TEXT("?") : SideName(Me), Stake));
		Out.StatusTone = ERYTactileHudTone::Neutral;
		Out.Controls.Add(FRYTactileHudControl(INVTEXT("E"), INVTEXT("Birak"), true));
		return true;
	}

	Out.Subtitle = bOppHere ? FText::FromString(FString::Printf(TEXT("Rakip: %s"), *NameOf(GetSidePrisoner(Opp)))) : INVTEXT("Rakip");
	Out.Progress = bFight ? FMath::Clamp(SecondsLeft / FightSeconds, 0.f, 1.f) : 0.f;
	Out.ProgressText = bFight ? FText::FromString(FString::Printf(TEXT("%d sn"), FMath::CeilToInt(SecondsLeft))) : INVTEXT("Bitti");

	const float Mine = GetBalanceFor(Local);
	FRYTactileHudMeter BalanceMeter;
	BalanceMeter.Label = INVTEXT("SEN  -  RAKIP");
	BalanceMeter.Value = FMath::Clamp(0.5f + 0.5f * Mine, 0.f, 1.f);
	BalanceMeter.ZoneMin = 0.5f;
	BalanceMeter.ZoneMax = 1.f;
	BalanceMeter.Tone = Mine > 0.1f ? ERYTactileHudTone::Good : (Mine < -0.1f ? ERYTactileHudTone::Bad : ERYTactileHudTone::Neutral);
	BalanceMeter.ValueText = Mine > 0.1f ? INVTEXT("Ondesin") : (Mine < -0.1f ? INVTEXT("Geridesin") : INVTEXT("Esit"));
	Out.Meters.Add(BalanceMeter);

	const bool bCramped = Me != INDEX_NONE && CrampLeft[Me] > 0.f;
	const float MyGrip = Me != INDEX_NONE ? Grip[Me] : 1.f;
	FRYTactileHudMeter GripMeter;
	GripMeter.Label = INVTEXT("KAVRAMA");
	GripMeter.Value = FMath::Clamp(MyGrip, 0.f, 1.f);
	GripMeter.ZoneMin = 0.35f;
	GripMeter.ZoneMax = 1.f;
	GripMeter.Tone = bCramped ? ERYTactileHudTone::Bad : (MyGrip < 0.35f ? ERYTactileHudTone::Warn : ERYTactileHudTone::Good);
	GripMeter.ValueText = bCramped ? INVTEXT("KRAMP") : FText::FromString(FString::Printf(TEXT("%d%%"), FMath::RoundToInt(MyGrip * 100.f)));
	Out.Meters.Add(GripMeter);

	const bool bOppSurge = Opp != INDEX_NONE && (SurgeMask & (1 << Opp)) != 0;
	const bool bMeBrace = Me != INDEX_NONE && (BraceMask & (1 << Me)) != 0;
	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	if (bOver)
	{
		const bool bWon = Me != INDEX_NONE && LastWinner == Me;
		Out.Status = LastWinner < 0 ? INVTEXT("Berabere!") : (bWon ? INVTEXT("Kazandin!") : INVTEXT("Kaybettin"));
		Out.StatusTone = LastWinner < 0 ? ERYTactileHudTone::Neutral : (bWon ? ERYTactileHudTone::Good : ERYTactileHudTone::Bad);
	}
	else if (bCramped)
	{
		Out.Status = INVTEXT("Kramp! Kolun kaydi, bekle...");
		Out.StatusTone = ERYTactileHudTone::Bad;
	}
	else if (Now - LocalCounterTime < 1.2)
	{
		const bool bMine = Me != INDEX_NONE && LastCounterSide == Me;
		Out.Status = bMine ? INVTEXT("Karsi hamle!") : INVTEXT("Rakip karsi hamle yapti!");
		Out.StatusTone = bMine ? ERYTactileHudTone::Good : ERYTactileHudTone::Bad;
	}
	else if (bOppSurge)
	{
		Out.Status = bMeBrace ? INVTEXT("Diren! Bitince bastir") : INVTEXT("Rakip yukleniyor - Sag Tik ile diren");
		Out.StatusTone = ERYTactileHudTone::Warn;
	}
	else if (MyGrip < 0.35f)
	{
		Out.Status = INVTEXT("Yavasla, kavraman bitiyor");
		Out.StatusTone = ERYTactileHudTone::Warn;
	}
	else if (Mine > 0.5f)
	{
		Out.Status = INVTEXT("Bastir, az kaldi!");
		Out.StatusTone = ERYTactileHudTone::Good;
	}
	else if (Mine < -0.5f)
	{
		Out.Status = INVTEXT("Dayan!");
		Out.StatusTone = ERYTactileHudTone::Bad;
	}

	Out.Controls.Add(FRYTactileHudControl(INVTEXT("LMB"), INVTEXT("It"), bFight && !bCramped && !bOppSurge));
	Out.Controls.Add(FRYTactileHudControl(INVTEXT("RMB"), INVTEXT("Diren (basili)"), bFight && bOppSurge));
	Out.Controls.Add(FRYTactileHudControl(INVTEXT("E"), INVTEXT("Birak")));
	return true;
}

void AArmWrestleTable::OnRep_Counters()
{
	if (Counters != SeenCounters)
	{
		++LocalCountersSeen;
		LocalCounterTime = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
		if (URYTactileFX::ShowsCosmetics(this))
		{
			const FVector At = GetActorTransform().TransformPosition(TableTopLocal() + FVector(0.f, 0.f, ForearmLength));
			URYTactileFX::Burst(this, At, FVector::UpVector, FRYBurstParams::Dust(FLinearColor(0.7f, 0.6f, 0.45f), 10));
			URYTactileFX::Sound(this, SlamSound, ERYProcSfx::Thud, At, 0.8f, 1.2f);
		}
	}
	SeenCounters = Counters;
}

FVector AArmWrestleTable::TableTopLocal() const
{
	float Top = PlatformHeight + TableHeight;
	if (TableMesh && TableMesh->GetStaticMesh())
	{
		const FBox B = TableMesh->GetStaticMesh()->GetBoundingBox();
		Top = (B.Max.Z * TableMesh->GetRelativeScale3D().Z) + TableMesh->GetRelativeLocation().Z;
	}
	return FVector(0.f, 0.f, Top);
}

void AArmWrestleTable::UpdateArmVisuals(float DeltaSeconds)
{
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	const bool bShow = State != EArmWrestleState::Idle;
	if (ArmParts.Num() == 0)
	{
		if (!bShow)
		{
			return;
		}
		UStaticMesh* Cube = ForearmMesh ? ForearmMesh.Get() : LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
		UStaticMesh* Ball = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere"));
		// 0, 1 forearms (side A from -X, B from +X); 2 the clasped fists; 3, 4 sleeves at the elbows (side colours)
		const FLinearColor Skin(0.86f, 0.62f, 0.46f);
		for (int32 i = 0; i < 5; ++i)
		{
			UStaticMeshComponent* M = NewObject<UStaticMeshComponent>(this, *FString::Printf(TEXT("ArmPart%d"), i));
			M->SetStaticMesh(i == 2 ? Ball : Cube);
			M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			M->SetupAttachment(RootComponent);
			M->RegisterComponent();
			const FLinearColor Col = i == 3 ? SideAColor : (i == 4 ? SideBColor : Skin);
			ArmMids.Add(URYTactileFX::Paint(M, Col, 0.35f)); // readable in the night yard too
			ArmParts.Add(M);
		}
	}

	// Waiting: only the waiting side's arm stands on its elbow pad; a match: both, hands clasped in the middle
	const bool bBoth = State == EArmWrestleState::Fight || State == EArmWrestleState::Over;
	const bool bSideShown[2] = { bShow && (bBoth || (OccupiedMask & 1) != 0), bShow && (bBoth || (OccupiedMask & 2) != 0) };
	for (int32 i = 0; i < ArmParts.Num(); ++i)
	{
		if (ArmParts[i])
		{
			// parts 0 / 3 belong to side A, 1 / 4 to side B, 2 (the fists) to whoever is there
			const bool bVisible = i == 2 ? (bSideShown[0] || bSideShown[1]) : bSideShown[(i == 1 || i == 4) ? 1 : 0];
			ArmParts[i]->SetVisibility(bVisible);
		}
	}

	// slam when a fight ends with a pinned hand
	if (PrevVisState == EArmWrestleState::Fight && State != EArmWrestleState::Fight && FMath::Abs(PrevVisBalance) > 0.6f)
	{
		const FVector At = GetActorTransform().TransformPosition(TableTopLocal());
		URYTactileFX::Sound(this, SlamSound, ERYProcSfx::Thud, At, 0.9f, 0.9f);
		URYTactileFX::Burst(this, At, FVector::UpVector, FRYBurstParams::Dust(FLinearColor(0.6f, 0.5f, 0.4f), 8));
	}
	PrevVisState = State;
	if (!bShow)
	{
		LocalArmTilt = 0.f;
		PrevVisBalance = 0.f;
		return;
	}

	// the clasped hands lean over with the balance (smoothed: Balance replicates in steps); side A wins towards its
	// own left (-Y), side B towards its left (+Y), as right hands do
	const float TargetTilt = bBoth ? Balance * 78.f : 0.f;
	LocalArmTilt = FMath::FInterpTo(LocalArmTilt, TargetTilt, DeltaSeconds, 12.f);
	const bool bFight = State == EArmWrestleState::Fight;
	const float Strain = bFight ? FMath::Clamp(FMath::Abs(Balance - PrevVisBalance) / FMath::Max(DeltaSeconds, 0.001f), 0.f, 2.f) : 0.f;
	PrevVisBalance = Balance;
	const float Now = GetWorld()->GetTimeSeconds();
	const float Shake = (bFight ? 0.25f : 0.f) + (bFight && SurgeMask != 0 ? 0.55f : 0.f) + Strain * 0.3f;
	const FVector Jit(0.f, FMath::Sin(Now * 41.f) * Shake, FMath::Sin(Now * 33.f + 0.7f) * Shake * 0.5f);

	const FVector Top = TableTopLocal() + FVector(0.f, 0.f, 4.f);
	const float ElbowX = ForearmLength * 0.55f;
	const FVector Elbow[2] = { Top + FVector(-ElbowX, 0.f, 0.f), Top + FVector(ElbowX, 0.f, 0.f) };
	const float Rad = FMath::DegreesToRadians(LocalArmTilt);
	FVector Hand = Top + FVector(0.f, -FMath::Sin(Rad) * ForearmLength, FMath::Cos(Rad) * ForearmLength) + Jit;
	if (!bBoth)
	{
		// one arm up on its pad, waiting for a hand to take
		const int32 Waiting = (OccupiedMask & 1) ? 0 : 1;
		Hand = Elbow[Waiting] + FVector(Waiting == 0 ? 6.f : -6.f, 0.f, ForearmLength);
	}
	for (int32 i = 0; i < 2; ++i)
	{
		const FVector Dir = Hand - Elbow[i];
		const float Len = Dir.Size();
		UStaticMeshComponent* Arm = ArmParts[i];
		Arm->SetRelativeLocation((Hand + Elbow[i]) * 0.5f);
		Arm->SetRelativeRotation(FRotationMatrix::MakeFromXZ(Dir / FMath::Max(Len, 1.f), FVector::RightVector ^ Dir).Rotator());
		Arm->SetRelativeScale3D(FVector(Len, 8.f, 8.5f) / 100.f);
		ArmParts[3 + i]->SetRelativeLocation(Elbow[i] - Dir.GetSafeNormal() * 6.f);
		ArmParts[3 + i]->SetRelativeRotation(Arm->GetRelativeRotation());
		ArmParts[3 + i]->SetRelativeScale3D(FVector(14.f, 11.f, 11.f) / 100.f);
		// a bracing or surging arm tenses (redder), a cramped arm goes pale
		if (ArmMids.IsValidIndex(i) && ArmMids[i])
		{
			const bool bTense = bFight && ((BraceMask | SurgeMask) & (1 << i)) != 0;
			const bool bCramp = bFight && CrampLeft[i] > 0.f;
			const FLinearColor Col = bCramp ? FLinearColor(0.80f, 0.74f, 0.70f)
				: bTense ? FLinearColor(0.92f, 0.42f, 0.32f) : FLinearColor(0.86f, 0.62f, 0.46f);
			ArmMids[i]->SetVectorParameterValue(TEXT("Color"), Col);
		}
	}
	ArmParts[2]->SetRelativeLocation(Hand);
	ArmParts[2]->SetRelativeScale3D(FVector(13.f, 11.f, 12.f) / 100.f);

	StrainTimer -= DeltaSeconds;
	if (bFight && StrainTimer <= 0.f)
	{
		StrainTimer = FMath::FRandRange(0.55f, 0.85f);
		URYTactileFX::Sound(this, StrainSound, ERYProcSfx::Strain, GetActorTransform().TransformPosition(Hand), 0.25f + 0.3f * FMath::Abs(Balance), FMath::FRandRange(0.85f, 1.05f));
	}
}
