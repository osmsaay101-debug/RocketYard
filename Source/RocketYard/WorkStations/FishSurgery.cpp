#include "WorkStations/FishSurgery.h"

#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"
#include "TimerManager.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/FishBellyView.h"
#include "WorkStations/FishSurgeryRules.h"
#include "WorkStations/SeaCatch.h"

namespace FishSurgery
{
	constexpr double BeforeFeet = 62.0;     // cm from him to the fish
	constexpr float HandPerLook = 0.5f;     // units of the rules per look unit
	constexpr float LooksAtIt = 1.7f;       // seconds the opened fish stays under his eyes
	constexpr float SharkOrgans = 0.72f;    // smaller for its belly, but twice as many

	const RYSurgery::FLogic* Local(const ACH_Prisoner* Prisoner)
	{
		const URYTactileComponent* Tactile = URYTactileComponent::FindFor(Prisoner);
		return Tactile ? static_cast<const RYSurgery::FLogic*>(Tactile->GetLocalTask()) : nullptr;
	}
}

AFishSurgery::AFishSurgery()
{
	bReplicates = true;
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickInterval = 0.25f;
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
	FishMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("FishMesh"));
	FishMesh->SetupAttachment(RootComponent);
	FishMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	FishMesh->SetCanEverAffectNavigation(false);
}

void AFishSurgery::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AFishSurgery, Fish);
	DOREPLIFETIME(AFishSurgery, bOpen);
}

// =====================================================================================================================
// Server: laying it down, taking it up again
// =====================================================================================================================

bool AFishSurgery::CanBegin(const ACH_Prisoner* Who)
{
	const URYTactileComponent* Tactile = URYTactileComponent::FindFor(Who);
	return Who && Who->HasAuthority() && Who->GetController() && Tactile && !Tactile->GetActiveStation() && !Who->IsTased() && !Who->IsGettingUp() && !Who->IsSeated()
		&& Who->GetCharacterMovement()->IsMovingOnGround();
}

FString AFishSurgery::WhyNot()
{
	return TEXT("Balığı kesmek için düz zeminde dur.");
}

AFishSurgery* AFishSurgery::BeginWithFish(ACH_Prisoner* Who, const FInventoryItemData& InFish)
{
	const FSeaCatchRow* Of = FRYSeaCatch::Of(InFish);
	if (!Who || !Who->HasAuthority())
	{
		return nullptr;
	}
	FInventoryItemData One = InFish;
	One.Quantity = 1;
	if (!Of || !CanBegin(Who))
	{
		ACaveOddity::GiveGoods(Who, One, true);
		if (APC_PrisonerController* PC = Of ? Cast<APC_PrisonerController>(Who->GetController()) : nullptr)
		{
			PC->Client_ShowStatusMessage(FText::FromString(WhyNot()), ENotifySeverity::Warning);
		}
		return nullptr;
	}
	// On the ground before him, across, its back a little into the sand
	const FRotator Facing(0.f, Who->GetActorRotation().Yaw, 0.f);
	const FVector Middle = Who->GetActorLocation();
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(FishSurgery), false, Who);
	FHitResult Hit;
	FVector At = Middle + Facing.Vector() * FishSurgery::BeforeFeet;
	if (Who->GetWorld()->LineTraceSingleByChannel(Hit, Middle, At, ECC_WorldStatic, Params))
	{
		At = Middle + Facing.Vector() * FMath::Max(20.0, Hit.Distance - 20.0);
	}
	const double Feet = Middle.Z - Who->GetSimpleCollisionHalfHeight();
	At.Z = Who->GetWorld()->LineTraceSingleByChannel(Hit, At, At - FVector(0.0, 0.0, 190.0), ECC_WorldStatic, Params) && Hit.ImpactPoint.Z > Feet - 45.0 ? Hit.ImpactPoint.Z : Feet;
	const double Back = Of->Mesh ? Of->Mesh->GetBoundingBox().Max.Z * FRYSeaCatch::SizeOf(One) : 8.0;
	At.Z += Back * 0.75;
	return Begin(Who, One, FTransform(FRotator(0.f, Facing.Yaw + 90.f, 180.f), At));
}

AFishSurgery* AFishSurgery::BeginWithShark(ACH_Prisoner* Who, const FTransform& OnItsBack, float Kg)
{
	return CanBegin(Who) ? Begin(Who, FRYSeaCatch::FishItem(ESeaCatchType::Shark, Kg), OnItsBack) : nullptr;
}

AFishSurgery* AFishSurgery::Begin(ACH_Prisoner* Who, const FInventoryItemData& InFish, const FTransform& Where)
{
	const FTransform At(Where.GetRotation(), Where.GetLocation());
	AFishSurgery* It = Who->GetWorld()->SpawnActorDeferred<AFishSurgery>(AFishSurgery::StaticClass(), At, Who, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (!It)
	{
		return nullptr;
	}
	// G-177: the actor is never anywhere without its fish
	It->Fish = InFish;
	It->Surgeon = Who;
	FRYSeaCatch::RollGems(InFish, It->Gems);
	It->FinishSpawning(At);
	It->ShowFish();
	URYTactileComponent* Tactile = URYTactileComponent::FindFor(Who);
	if (!Tactile || !Tactile->ServerBeginSession(It))
	{
		It->Finish();
		return nullptr;
	}
	return It;
}

void AFishSurgery::Finish()
{
	if (!HasAuthority() || bOver)
	{
		return;
	}
	bOver = true;
	ACH_Prisoner* Who = Surgeon.Get();
	if (!IsShark())
	{
		if (!bCutBegun && Who)
		{
			ACaveOddity::GiveGoods(Who, Fish, true);
		}
		else
		{
			const FRotator Lying(0.f, GetActorRotation().Yaw, 0.f);
			ACaveOddity::PopGoods(GetWorld(), bCutBegun ? FRYSeaCatch::Spoiled(Fish) : Fish, GetActorLocation() + FVector(0.0, 0.0, 6.0), FVector::ZeroVector, &Lying);
		}
		if (bCutBegun && bOpen && Who && Who->GetStashComponent())
		{
			if (Who->GetController())
			{
				Who->GetStashComponent()->GiveTallow();
			}
			else
			{
				// G-175: he is leaving, his bag is packed already: beside the fish
				ACaveOddity::PopGoods(GetWorld(), UCOMP_PrisonerStash::MakeTallow(), GetActorLocation() + FVector(0.0, 0.0, 25.0), FVector::ZeroVector);
			}
		}
	}
	OnOver.Broadcast(bCutBegun);
	SetActorHiddenInGame(true);
	SetLifeSpan(0.2f); // (the session that has just ended still holds this actor)
}

void AFishSurgery::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!HasAuthority() || bOver)
	{
		return;
	}
	// Whoever cut has left the game, or his session ended without a word
	const URYTactileComponent* Tactile = URYTactileComponent::FindFor(Surgeon.Get());
	Alone = Tactile && Tactile->IsWorkingAt(this) ? 0.f : Alone + DeltaSeconds;
	if (Alone > FishSurgery::LooksAtIt + 1.f)
	{
		Finish();
	}
}

bool AFishSurgery::GetLeftFish(FInventoryItemData& Out) const
{
	Out = bCutBegun ? FRYSeaCatch::Spoiled(Fish) : Fish;
	return !bOver && !IsShark() && !Fish.ItemId.IsNone();
}

void AFishSurgery::EndPlay(const EEndPlayReason::Type Reason)
{
	if (IsValid(View))
	{
		View->Destroy();
	}
	View = nullptr;
	Super::EndPlay(Reason);
}

void AFishSurgery::TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason)
{
	if (Reason == ERYTactileEndReason::Finished && !bOver)
	{
		FTimerHandle Later; // his own machine still shows him the last gem
		GetWorldTimerManager().SetTimer(Later, this, &AFishSurgery::Finish, FishSurgery::LooksAtIt, false);
		return;
	}
	Finish();
}

// =====================================================================================================================
// The rules
// =====================================================================================================================

TSharedPtr<FRYTaskLogic> AFishSurgery::MakeHandGame() const
{
	return MakeShared<RYSurgery::FLogic>();
}

void AFishSurgery::TaskParams(APC_PrisonerController* PC, TArray<float>& Out) const
{
	const FSeaCatchRow* Of = Row();
	Out = { Of && Of->BellyHalfLength > 0.f ? Of->BellyHalfWidth / Of->BellyHalfLength * static_cast<float>(RYSurgery::HalfLength) : 4.f,
		IsShark() ? FishSurgery::SharkOrgans : 1.f, IsShark() ? 2.f : 1.f, static_cast<float>(Gems.Num()) };
	for (const FInventoryItemData& Gem : Gems)
	{
		Out.Add(static_cast<float>(FMath::Max(0, FRYSeaCatch::GemIds().IndexOfByKey(Gem.ItemId))));
	}
}

void AFishSurgery::TaskServerEvent(APC_PrisonerController* PC, const FRYTaskEvent& Event, const FRYTaskLogic& Logic)
{
	if (!HasAuthority() || bOver)
	{
		return;
	}
	const int32 Index = static_cast<int32>(Event.A);
	switch (Event.Id)
	{
	case RYSurgery::EvBegun:
		bCutBegun = true;
		break;
	case RYSurgery::EvOpen:
		bOpen = true;
		OnRep_Fish();
		ForceNetUpdate();
		break;
	case RYSurgery::EvGem:
		// Each one once, straight into his hidden bag: whoever sees him at it sees that too
		if (PC && Gems.IsValidIndex(Index) && !(GemsOut & (1u << Index)))
		{
			GemsOut |= 1u << Index;
			PC->OfferContrabandFind(Gems[Index], this);
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("%s çıktı!"), *Gems[Index].DisplayName.ToString())), ENotifySeverity::Success);
		}
		break;
	default:
		break;
	}
}

void AFishSurgery::TaskServerFinished(APC_PrisonerController* PC, int32 Outcome, int32 Grade, const FRYTaskLogic& Logic, FString& OutReward)
{
	OutReward = Grade > 0 ? FString::Printf(TEXT("%d mücevher"), Grade) : FString(IsShark() ? TEXT("Bomboş!") : TEXT("Bomboş! Balık da mundar oldu"));
}

// =====================================================================================================================
// What everybody sees
// =====================================================================================================================

const FSeaCatchRow* AFishSurgery::Row() const
{
	return FRYSeaCatch::Of(Fish);
}

bool AFishSurgery::IsShark() const
{
	return Fish.Variant == FRYSeaCatch::RowName(ESeaCatchType::Shark);
}

void AFishSurgery::OnRep_Fish()
{
	ShowFish();
	BeginLate();
}

void AFishSurgery::ShowFish()
{
	const FSeaCatchRow* Of = Row();
	if (!Of)
	{
		return;
	}
	UStaticMesh* Mesh = (bOpen || bOpenHere) && Of->OpenMesh ? Of->OpenMesh : Of->Mesh;
	if (FishMesh->GetStaticMesh() != Mesh)
	{
		FishMesh->SetStaticMesh(Mesh);
	}
	FishMesh->SetRelativeScale3D(FVector(FRYSeaCatch::SizeOf(Fish)));
}

float AFishSurgery::Scale() const
{
	const FSeaCatchRow* Of = Row();
	return (Of ? FMath::Max(1.f, Of->BellyHalfLength) : 8.f) * FRYSeaCatch::SizeOf(Fish) / static_cast<float>(RYSurgery::HalfLength);
}

FTransform AFishSurgery::Work() const
{
	const FSeaCatchRow* Of = Row();
	// It lies on its back: the mesh's -Z looks up at him
	return FTransform(GetActorQuat() * FRotator(0.f, 0.f, 180.f).Quaternion(), FishMesh->GetComponentTransform().TransformPosition(Of ? Of->BellyAt : FVector::ZeroVector));
}

// =====================================================================================================================
// His own machine
// =====================================================================================================================

void AFishSurgery::BeginLate()
{
	if (ACH_Prisoner* Waiting = PendingPrisoner.Get(); Waiting && Row())
	{
		TactileLocalBegin(Waiting);
	}
}

void AFishSurgery::TactileLocalBegin(ACH_Prisoner* Prisoner)
{
	const FSeaCatchRow* Of = Row();
	if (IsValid(View) || !GetWorld() || !Prisoner)
	{
		return;
	}
	PendingPrisoner = Of ? nullptr : Prisoner; // G-177: OnRep_Fish and TactileLocalTick begin it as soon as the fish is known here
	if (!Of)
	{
		return;
	}
	ShowFish();
	FFishBellySpot Spot;
	Spot.Work = Work();
	Spot.Unit = Scale();
	const float Size = FRYSeaCatch::SizeOf(Fish);
	Spot.Depth = FMath::Min(FMath::Max(1.f, Of->BellyDepth) * Size / Spot.Unit, 4.6f); // it is full: what is in it lies right under the edge
	Spot.Side = FVector::DotProduct(Prisoner->GetActorLocation() - Spot.Work.GetLocation(), Spot.Work.GetUnitAxis(EAxis::Y)) >= 0.0 ? 1.f : -1.f;
	const double Back = Of->Mesh ? Of->Mesh->GetBoundingBox().Max.Z : 8.0;
	Spot.Ground = static_cast<float>(-(Back * 0.75 - Of->BellyAt.Z) * Size / Spot.Unit);
	for (const FVector2D& P : Of->CutLine)
	{
		Spot.Height.Add(FVector2D((P.X - Of->BellyAt.X), -(P.Y - Of->BellyAt.Z)) * (Size / Spot.Unit));
	}
	Spot.Height.Sort([](const FVector2D& A, const FVector2D& B) { return A.X < B.X; });
	Hand = FVector2D(RYSurgery::CutFrom - 2.5, 2.5 * Spot.Side);
	FActorSpawnParameters Params;
	Params.Owner = this;
	Params.ObjectFlags |= RF_Transient;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	View = GetWorld()->SpawnActor<AFishBellyView>(AFishBellyView::StaticClass(), Spot.Work, Params);
	if (View)
	{
		View->Begin(Spot);
	}
	bPressing = false;
}

void AFishSurgery::TactileLocalEnd(ACH_Prisoner* Prisoner)
{
	if (IsValid(View))
	{
		View->Destroy();
	}
	View = nullptr;
	PendingPrisoner = nullptr;
	bPressing = false;
}

bool AFishSurgery::TactileLocalLook(ACH_Prisoner* Prisoner, const FVector2D& Move)
{
	if (View)
	{
		const float Side = FVector::DotProduct(Prisoner->GetActorLocation() - View->GetActorLocation(), View->GetActorRightVector()) >= 0.0 ? 1.f : -1.f;
		Hand.X = FMath::Clamp(Hand.X + Move.X * FishSurgery::HandPerLook * Side, -RYSurgery::HandX, RYSurgery::HandX);
		Hand.Y = FMath::Clamp(Hand.Y - Move.Y * FishSurgery::HandPerLook * Side, -RYSurgery::HandY, RYSurgery::HandY);
	}
	return View != nullptr;
}

bool AFishSurgery::TactilePointer(FVector& OutAt) const
{
	if (!View)
	{
		return false;
	}
	OutAt = View->World(Hand.X, Hand.Y, 0.0);
	return true;
}

void AFishSurgery::TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	URYTactileComponent* Tactile = URYTactileComponent::FindFor(Prisoner);
	if (!Tactile || !View || !Tactile->GetLocalTask() || (Action != ERYTactileAction::Press && Action != ERYTactileAction::Release))
	{
		return;
	}
	bPressing = Action == ERYTactileAction::Press;
	Tactile->LocalTaskInput(bPressing ? RYSurgery::InPress : RYSurgery::InRelease, FMath::RoundToInt32(Hand.X * 100.0), FMath::RoundToInt32(Hand.Y * 100.0));
}

void AFishSurgery::TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim)
{
	URYTactileComponent* Tactile = URYTactileComponent::FindFor(Prisoner);
	BeginLate();
	if (!Tactile || !View)
	{
		return;
	}
	if (bPressing)
	{
		Tactile->LocalTaskAim(RYSurgery::InMove, FMath::RoundToInt32(Hand.X * 100.0), FMath::RoundToInt32(Hand.Y * 100.0), 2, 4);
	}
	if (const RYSurgery::FLogic* Rules = FishSurgery::Local(Prisoner))
	{
		View->Show(*Rules, Hand, bPressing, DeltaSeconds);
	}
	FVector ViewLocation;
	FRotator ViewRotation;
	float ViewFov;
	View->GetView(ViewLocation, ViewRotation, ViewFov);
	Tactile->LocalHoldCloseUp(ViewLocation, ViewRotation, ViewFov);
}

void AFishSurgery::Debug_Hand(ACH_Prisoner* Prisoner, FVector2D To, int32 Press)
{
#if !UE_BUILD_SHIPPING
	Hand = To;
	if (Press >= 0)
	{
		TactileLocalInput(Prisoner, Press > 0 ? ERYTactileAction::Press : ERYTactileAction::Release, FRYTactileAim());
	}
#endif
}

TArray<FVector4> AFishSurgery::Debug_Inside(const ACH_Prisoner* Prisoner, bool bGems) const
{
	TArray<FVector4> Out;
#if !UE_BUILD_SHIPPING
	if (const RYSurgery::FLogic* Rules = FishSurgery::Local(Prisoner))
	{
		for (const RYSurgery::FOrgan& O : Rules->Organs)
		{
			if (!bGems) { Out.Emplace(O.X, O.Y, O.Kind + 100.0 * O.Layer, O.bOut ? 1.0 : 0.0); }
		}
		for (const RYSurgery::FGem& G : Rules->Gems)
		{
			if (bGems) { Out.Emplace(G.X, G.Y, Rules->IsBare(G) ? 1.0 : 0.0, G.bTaken ? 1.0 : 0.0); }
		}
	}
#endif
	return Out;
}

void AFishSurgery::HandGameEvent(ACH_Prisoner* Prisoner, const FRYTaskEvent& Event, const FRYTaskLogic& Logic)
{
	if (Event.Id == RYSurgery::EvOpen)
	{
		bOpenHere = true;
		ShowFish();
	}
	if (View)
	{
		View->React(Prisoner, Event, static_cast<const RYSurgery::FLogic&>(Logic));
	}
}

bool AFishSurgery::TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const
{
	const RYSurgery::FLogic* Rules = FishSurgery::Local(Local);
	Out.bThin = true;
	if (!Rules || !Rules->bOpen)
	{
		Out.Controls.Emplace(INVTEXT("LMB"), INVTEXT("Karnını çizgi boyunca yavaşça kes (basılı tut)"), Rules && !Rules->bCutting);
		Out.Controls.Emplace(INVTEXT("E"), Rules && Rules->bBegun ? INVTEXT("Bırak") : INVTEXT("Vazgeç"));
		if (Rules && Rules->Slips > 0 && !Rules->bCutting)
		{
			Out.StatusTone = ERYTactileHudTone::Warn;
			Out.Status = INVTEXT("Kaydı! Kaldığın yerden devam et");
		}
		return true;
	}
	Out.Controls.Emplace(INVTEXT("LMB"), INVTEXT("Organı tut, kenara it ya da dışarı at"), Rules->Held < 0);
	Out.Controls.Emplace(INVTEXT("E"), INVTEXT("Bırak"));
	const int32 Taken = Rules->NumTaken();
	if (Rules->Outcome != 0)
	{
		Out.StatusTone = Taken > 0 ? ERYTactileHudTone::Good : ERYTactileHudTone::Bad;
		Out.Status = Taken > 0 ? FText::FromString(FString::Printf(TEXT("%d mücevher! Başka bir şey yok"), Taken)) : INVTEXT("Bomboş!");
	}
	else if (Rules->bBurst)
	{
		Out.StatusTone = ERYTactileHudTone::Bad;
		Out.Status = INVTEXT("Öd kesesi patladı!");
	}
	else
	{
		Out.StatusTone = Taken > 0 ? ERYTactileHudTone::Good : ERYTactileHudTone::Neutral;
		Out.Status = Taken > 0 ? FText::FromString(FString::Printf(TEXT("%d mücevher"), Taken)) : INVTEXT("Yeşil keseye dokunma");
	}
	return true;
}
