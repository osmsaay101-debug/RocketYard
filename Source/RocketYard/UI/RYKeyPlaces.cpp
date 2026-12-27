// Rocket Yard — G-220: where the key stands on each thing: one fixed place, whatever point of the thing he looks at. All of them are here, so
// they can be moved in one file. A thing that is not in this list carries its key in the middle of what is seen of it (RYKeyMarks::PlaceOn).

#include "UI/RYKeyMark.h"
#include "Activities/ArmWrestleTable.h"
#include "Activities/CasinoGame.h"
#include "Activities/ClubStage.h"
#include "Activities/DiceDealer.h"
#include "Activities/DormCanteen.h"
#include "Activities/DormFixture.h"
#include "Activities/GymStation.h"
#include "Activities/PrizeWheel.h"
#include "Activities/SeatedGameTable.h"
#include "Activities/SlotMachine.h"
#include "Activities/SolitaryCell.h"
#include "Activities/TableTea.h"
#include "AI_And_Events/BlackMarketShipBase.h"
#include "AI_And_Events/DormBridgeGate.h"
#include "AI_And_Events/DormEscapePoster.h"
#include "AI_And_Events/DormMainDoor.h"
#include "AI_And_Events/PirateBoatBase.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/InteractableInterface.h"
#include "Engine/World.h"
#include "Escape/RocketCargo.h"
#include "Escape/RocketChair.h"
#include "Escape/RocketDelivery.h"
#include "Escape/RocketFitSpot.h"
#include "Escape/RocketLaunchButton.h"
#include "Escape/RocketSiteBase.h"
#include "GameFramework/Pawn.h"
#include "Player/CH_Prisoner.h"
#include "WorkStations/BrakeCart.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/DailyCave.h"
#include "WorkStations/DailyLabyrinthMine.h"
#include "WorkStations/FarmCropPlot.h"
#include "WorkStations/FishScale.h"
#include "WorkStations/MineElevator.h"
#include "WorkStations/QuotaDropoffActor.h"
#include "WorkStations/SmeltingFurnace.h"
#include "WorkStations/ToolBench.h"
#include "WorkStations/TunnelMine.h"
#include "WorkStations/Tuktuk.h"
#include "WorkStations/VoxelMineGrid.h"

namespace KeyPlaces
{
	/** Nothing carries its key higher over its foot than that (cm): about the chest */
	constexpr double Highest = 125.0;

	/** The middle of a part; false: it is not there */
	bool Middle(const UPrimitiveComponent* Part, FVector& Out, double Up = 0.0)
	{
		if (!Part || Part->Bounds.SphereRadius < 1.f)
		{
			return false;
		}
		Out = Part->Bounds.Origin + FVector(0.0, 0.0, Up);
		return true;
	}

	/** Lying on it, in the middle */
	bool OnTop(const UPrimitiveComponent* Part, FVector& Out)
	{
		return Middle(Part, Out, Part ? Part->Bounds.BoxExtent.Z : 0.0);
	}

	/** In its middle, but not over his head */
	bool InReach(const UPrimitiveComponent* Part, FVector& Out)
	{
		if (!Middle(Part, Out))
		{
			return false;
		}
		Out.Z = FMath::Min(Out.Z, Part->Bounds.Origin.Z - Part->Bounds.BoxExtent.Z + Highest);
		return true;
	}

	/** On the chest of somebody who stands there */
	bool OnChest(const USceneComponent* Body, FVector& Out)
	{
		Out = Body ? Body->GetComponentLocation() + FVector(0.0, 0.0, 118.0) : FVector::ZeroVector;
		return Body != nullptr;
	}

	/** The part he looks at; of a mesh that stands in many places the one of them */
	bool OfHit(const FHitResult& Hit, FVector& Out)
	{
		if (const UInstancedStaticMeshComponent* Many = Cast<UInstancedStaticMeshComponent>(Hit.GetComponent()))
		{
			FTransform At;
			if (Many->GetStaticMesh() && Many->GetInstanceTransform(Hit.Item, At, true))
			{
				Out = At.TransformPosition(Many->GetStaticMesh()->GetBounds().Origin);
				return true;
			}
		}
		return Middle(Hit.GetComponent(), Out);
	}
}

FVector RYKeyMarks::PlaceOn(const FHitResult& Hit)
{
	FVector Place;
	const AActor* Thing = Hit.GetActor();
	if (const IInteractableInterface* Usable = Cast<IInteractableInterface>(Thing); Usable && Usable->GetKeyPlace(Hit, Place))
	{
		return Place;
	}
	if (const APawn* Somebody = Cast<APawn>(Thing))
	{
		return Somebody->GetActorLocation() + FVector(0.0, 0.0, 30.0);
	}
	FBox Seen(ForceInit);
	if (Thing)
	{
		Thing->ForEachComponent<UMeshComponent>(false, [&Seen](const UMeshComponent* Part)
		{
			if (Part->IsVisible() && !Part->bHiddenInGame && Part->Bounds.SphereRadius > 1.f)
			{
				Seen += Part->Bounds.GetBox();
			}
		});
	}
	if (!Seen.IsValid)
	{
		return KeyPlaces::OfHit(Hit, Place) ? Place : FVector(Hit.ImpactPoint);
	}
	Place = Seen.GetCenter();
	Place.Z = FMath::Min(Place.Z, Seen.Min.Z + KeyPlaces::Highest);
	return Place;
}

// ---- the dorm island

bool ADormCanteen::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const
{
	return Products.IsValidIndex(LookedAt) ? KeyPlaces::Middle(Products[LookedAt], OutPlace) : KeyPlaces::Middle(Window, OutPlace);
}

bool AGymStation::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return KeyPlaces::Middle(InteractBox, OutPlace, Type == EGymStationType::PullUp ? 14.0 : 0.0); } // on the bar itself
bool ASeatedGameTable::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return KeyPlaces::OnTop(TableMesh, OutPlace); }
bool ATableTea::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return KeyPlaces::OfHit(Hit, OutPlace); } // the glass
bool ADormFixture::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return KeyPlaces::Middle(InteractBox, OutPlace); }
bool AArmWrestleTable::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return KeyPlaces::Middle(InteractBox, OutPlace); }
bool ASolitaryCell::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return KeyPlaces::Middle(LockCase, OutPlace); }
bool ADormEscapePoster::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return KeyPlaces::Middle(InteractBox, OutPlace); }
bool ADormMainDoor::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return KeyPlaces::InReach(LockMesh, OutPlace); }
bool ADormBridgeGate::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return KeyPlaces::InReach(GateBlocker, OutPlace); }

// ---- ships

bool ACasinoGame::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return KeyPlaces::Middle(InteractBox, OutPlace); }
bool ASlotMachine::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return KeyPlaces::Middle(Lever, OutPlace); }
bool APrizeWheel::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return KeyPlaces::Middle(Rotor, OutPlace); }
bool ADiceDealer::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return KeyPlaces::OnTop(TableMesh, OutPlace); }
bool ABlackMarketShipBase::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return KeyPlaces::OnChest(SmugglerMesh, OutPlace); }
bool APirateBoatBase::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return KeyPlaces::OnChest(CaptainMesh, OutPlace); }

bool AClubStage::LookPlace(const ACH_Prisoner* Prisoner, FVector& OutPlace)
{
	const AClubStage* Stage = Get(Prisoner);
	if (!Stage || !Stage->Fit || !Stage->IsOpen() || !Stage->CanUseClub(Prisoner))
	{
		return false;
	}
	const FLook Look = Stage->FindLook(Prisoner);
	switch (Look.What)
	{
	case ELook::Drink:     return !DrinkOf(Prisoner) && KeyPlaces::Middle(Stage->DrinkBoxes[Look.Index], OutPlace);
	case ELook::Seat:      return KeyPlaces::OnTop(Stage->SeatBoxes[Look.Index], OutPlace);
	case ELook::Performer: OutPlace = Stage->GetPerformerLocation() + FVector(0.0, 0.0, 105.0); return true;
	default:               return false;
	}
}

// ---- the rocket

bool ARocketSiteBase::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return KeyPlaces::InReach(ConsoleMesh, OutPlace); }
bool ARocketFitSpot::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return KeyPlaces::Middle(Touch, OutPlace); }
bool ARocketCargo::HandsPlace(const ACH_Prisoner* Prisoner, FVector& OutPlace)
{
	const ARocketCargo* Held = CarriedBy(Prisoner);
	const ARocketFitSpot* Spot = Held && Held->Site && Held->Site->IsPartOpen(Held->Number) ? Held->Site->GetFitSpot(Held->Number) : nullptr;
	return Spot && Spot->IsNear(Prisoner) && Spot->GetKeyPlace(FHitResult(), OutPlace);
}

bool ARocketLaunchButton::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return KeyPlaces::Middle(InteractBox, OutPlace); }
bool ARocketDelivery::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return KeyPlaces::InReach(NetBox, OutPlace); }
bool ARocketChair::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return KeyPlaces::Middle(Body, OutPlace); }

// ---- work

bool AToolBench::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return KeyPlaces::InReach(BenchMesh, OutPlace); } // not its roof
bool AFishScale::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return KeyPlaces::Middle(Body, OutPlace); }
bool AQuotaDropoffActor::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return KeyPlaces::InReach(DropoffMesh, OutPlace); }
bool ACornStalkHarvestActor::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return KeyPlaces::Middle(DroopingCobMesh, OutPlace); }
bool ASmeltingFurnace::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return KeyPlaces::InReach(FurnaceMesh, OutPlace); }
bool ASmeltingBellows::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return KeyPlaces::Middle(Handle, OutPlace); }

bool ATuktuk::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const
{
	if (Now_.Stand != ETuktukStand::Wheels)
	{
		return KeyPlaces::Middle(Cab, OutPlace);
	}
	if (Hit.GetComponent() == Gate)
	{
		return KeyPlaces::Middle(Gate, OutPlace);
	}
	if (IsBehindCab(Hit.ImpactPoint))
	{
		return KeyPlaces::Middle(Bed, OutPlace);
	}
	const int32 Seat = FreeSeatNear(Hit.ImpactPoint);
	if (!Seats.IsValidIndex(Seat))
	{
		return KeyPlaces::Middle(Cab, OutPlace);
	}
	OutPlace = Seats[Seat]->GetComponentTransform().TransformPosition(FVector(-20.0, 0.0, 62.0)); // where his chest will be
	return true;
}

bool ABrakeCart::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const
{
	return KeyPlaces::Middle(IsTipped() ? static_cast<const UPrimitiveComponent*>(Chassis) : Hit.GetComponent() == BrakeAim ? BrakeAim : StepAim, OutPlace);
}

bool ACaveHopper::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const
{
	// its two grips, and the tub between them (UseFor)
	const double Along = GetActorTransform().InverseTransformPosition(Hit.ImpactPoint).X;
	const bool bThere = KeyPlaces::Middle(Tub, OutPlace);
	if (bThere && FMath::Abs(Along) > 68.0)
	{
		OutPlace += GetActorForwardVector() * (FMath::Sign(Along) * 74.0);
	}
	return bThere;
}

// ---- the caves and the mine: many parts in one actor

bool ADailyCave::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return KeyPlaces::OfHit(Hit, OutPlace); }
bool ADailyLabyrinthMine::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return KeyPlaces::OfHit(Hit, OutPlace); }
bool ATunnelMine::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return KeyPlaces::OfHit(Hit, OutPlace); }
bool AMineElevator::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return KeyPlaces::OfHit(Hit, OutPlace); }
bool AMineShaftFloorModule::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return KeyPlaces::Middle(InteractBox, OutPlace); }

bool AVoxelMineGrid::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const
{
	// the whole frame of a cell is one thing: the cell that would be built
	const int32 Cell = FindClosestUnsupportedCell(Hit.TraceStart, 400.f);
	if (Cell == INDEX_NONE)
	{
		return KeyPlaces::OfHit(Hit, OutPlace);
	}
	int32 Slice, X, Y;
	IndexToCoords(Cell, Slice, X, Y);
	OutPlace = GetActorTransform().TransformPosition(CellLocalCenter(Slice, X, Y));
	return true;
}

// ---- what he carries, put where he looks

bool ACaveOddity::HandsPlace(const ACH_Prisoner* Prisoner, FVector& OutPlace)
{
	const ACaveOddity* Other = nullptr;
	if (const ACaveOddity* Held = CarriedBy(Prisoner))
	{
		const bool bStone = Held->IsGoodsPiece() && Held->Goods.ItemId == FName(TEXT("Stone"));
		if (const ACaveHopper* Into = bStone || (!Held->IsGoodsPiece() && Held->IsLoot()) ? HopperInReach(Prisoner) : nullptr; Into && Into->Room() > 0)
		{
			OutPlace = Into->GetActorLocation() + FVector(0.0, 0.0, 40.0);
			return true;
		}
		AActor* Goal = nullptr;
		FHitResult Hit;
		if ((!Held->IsGoodsPiece() && !Held->IsLoot()) || Held->GoalOf(Prisoner, Goal, nullptr, &Hit) == EGoal::None || !Goal)
		{
			return false;
		}
		if (Hit.GetActor() != Goal) // on top of a load, or a fish beside the point he looks at
		{
			const ATuktuk* Tuktuk = Cast<ATuktuk>(Goal);
			return Tuktuk ? Tuktuk->GetKeyPlace(Hit, OutPlace) : (OutPlace = Goal->GetActorLocation(), true);
		}
		OutPlace = RYKeyMarks::PlaceOn(Hit);
		return true;
	}
	if (!Prisoner || HelpedBy(Prisoner) || SatOn(Prisoner))
	{
		return false;
	}
	Other = CatchInReach(Prisoner);
	Other = Other ? Other : HelpInReach(Prisoner);
	if (Other)
	{
		OutPlace = Other->GetActorLocation();
	}
	return Other != nullptr;
}
