// G-89: goods as single pieces in the world - wood, corn, fish, stone. Picked up, put down where one aims, stacked, driven on the
// tuktuk's bed, given to the quota box. The carrying itself is that of every find (CaveOddity.cpp).
#include "WorkStations/CaveOddity.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Components/ShapeComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYUseKeys.h"
#include "Core/RY_PersistTypes.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_ChainSaw.h"
#include "Player/COMP_FishingNet.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/COMP_SoilVacuum.h"
#include "UI/ItemUpgradePreviewStage.h"
#include "WorkStations/BaitGrinder.h"
#include "WorkStations/BrakeCart.h"
#include "WorkStations/FishingBobber.h"
#include "WorkStations/CaughtSeaActor.h"
#include "WorkStations/CornBasketCobs.h"
#include "WorkStations/DailyCave.h"
#include "WorkStations/DailyLabyrinthMine.h"
#include "WorkStations/FarmBasketRack.h"
#include "WorkStations/FarmCropPlot.h"
#include "WorkStations/FishBasketFish.h"
#include "WorkStations/FishScale.h"
#include "WorkStations/FishSurgery.h"
#include "WorkStations/MineElevator.h"
#include "WorkStations/QuotaDropoffActor.h"
#include "WorkStations/SmeltingFurnace.h"
#include "WorkStations/Tuktuk.h"
#include "WorkStations/TunnelMine.h"
#include "WorkStations/VoxelMineGrid.h"
#include "WorkStations/OddityLocal.h"
#include "Environment/SeaWaterVolume.h"

namespace
{
	/** Handed out one by one up to here; more at once (old saves, the developers' kit) come as one crate */
	constexpr int32 MostSingles = 8;
	/** So many pieces of goods may exist; past it the one that has lain on the ground longest goes */
	constexpr int32 MostPieces = 300;
	/** Corn goes by its old name (the quota's) */
	const FName CornId(TEXT("Hay"));
	const FName FishId(TEXT("Fish"));

	/** So many can lie in the heap */
	int32 HeapPlaces(bool bCorn) { return bCorn ? static_cast<int32>(UE_ARRAY_COUNT(CornBasket::Cobs)) : static_cast<int32>(UE_ARRAY_COUNT(FishBasket::Fish)); }

	/** Side by side before his feet, never on the far side of a wall. Out = the way from him to there */
	FVector BeforeFeet(const ACH_Prisoner& Who, int32 Index, FVector& Out)
	{
		const FVector Middle = Who.GetActorLocation();
		Out = FRotator(0.f, Who.GetActorRotation().Yaw + (Index % 2 ? 1.f : -1.f) * ((Index + 1) / 2) * 28.f, 0.f).Vector();
		const FVector At = Middle + Out * 72.0;
		FHitResult Wall;
		const FCollisionQueryParams Params(SCENE_QUERY_STAT(GoodsGiven), false, &Who);
		return Who.GetWorld()->LineTraceSingleByChannel(Wall, Middle, At + Out * 30.0, ECC_WorldStatic, Params) ? Middle + Out * FMath::Max(0.0, Wall.Distance - 40.0) : At;
	}

	/** G-118: the living fish that flops where he aims. It never lies still: a hand's breadth beside it counts too */
	ACaughtSeaActor* FloppingAt(const UWorld* World, const FVector& Where)
	{
		ACaughtSeaActor* Found = nullptr;
		double Best = 70.0;
		for (TActorIterator<ACaughtSeaActor> It(World); It; ++It)
		{
			const double Far = FVector::Dist(It->GetActorLocation(), Where);
			if (Far < Best && It->IsLivingFish() && It->GetCatchState() == ECaughtSeaState::FloppingOnGround)
			{
				Best = Far;
				Found = *It;
			}
		}
		return Found;
	}

	FName GoodsRow(const UDataTable* Table, const FInventoryItemData& Item)
	{
		static const FName Crate(TEXT("Goods_Other"));
		if (!Table || Item.Quantity > MostSingles)
		{
			return Crate;
		}
		if (Item.ItemId == FishId || Item.ItemId == FRYSeaCatch::SpoiledId)
		{
			const FName Kind(*FString::Printf(TEXT("Goods_%s"), *Item.Variant.ToString()));
			return !Item.Variant.IsNone() && Table->GetRowMap().Contains(Kind) ? Kind
				: FName(Item.DisplayName.ToString().Contains(TEXT("Uskumru")) ? TEXT("Goods_Mackerel") : TEXT("Goods_Fish"));
		}
		const FName Own(*FString::Printf(TEXT("Goods_%s"), *Item.ItemId.ToString()));
		return Table->GetRowMap().Contains(Own) ? Own : Crate;
	}

	template <typename FnType>
	void EachPiece(const UWorld* World, FnType Fn)
	{
		// A copy: what is called may destroy pieces
		const TArray<TWeakObjectPtr<ACaveOddity>> Now = OddLocal::All;
		for (const TWeakObjectPtr<ACaveOddity>& Weak : Now)
		{
			if (ACaveOddity* O = Weak.Get(); IsValid(O) && O->GetWorld() == World)
			{
				Fn(O);
			}
		}
	}
}

// =====================================================================================================================
// Coming and going
// =====================================================================================================================

ACaveOddity* ACaveOddity::PopGoods(UWorld* World, const FInventoryItemData& Item, const FVector& Where, const FVector& Toss, const FRotator* Facing)
{
	if (!World || World->GetNetMode() == NM_Client || !IsGoods(Item))
	{
		return nullptr;
	}
	int32 Pieces = 0;
	ACaveOddity* Oldest = nullptr; // the list is in the order they came
	EachPiece(World, [&](ACaveOddity* O)
	{
		if (O->IsGoodsPiece() && !O->IsBasket()) // a basket is never cleared away
		{
			++Pieces;
			Oldest = Oldest ? Oldest : (O->Place == EPlace::Resting && !O->GetAttachParentActor() ? O : nullptr);
		}
	});
	if (Pieces >= MostPieces && Oldest)
	{
		Oldest->Destroy();
	}
	ACaveOddity* Piece = Make(World, GoodsRow(GetDefault<ACaveOddity>()->Table, Item), 0, NoLuck, Where, Toss);
	if (Piece)
	{
		Piece->Goods = Item;
		Piece->Goods.Quantity = FMath::Max(1, Item.Quantity);
		Piece->Goods.SlotIndex = INDEX_NONE;
		Piece->ApplyRow(); // G-163: as big as this fish is heavy
		if (Facing)
		{
			Piece->SetActorRotation(*Facing, ETeleportType::TeleportPhysics);
			Piece->Body->SetPhysicsAngularVelocityInDegrees(FVector::ZeroVector);
		}
	}
	return Piece;
}

void ACaveOddity::GiveGoods(ACH_Prisoner* To, const FInventoryItemData& Item, bool bPutToolAway)
{
	if (!To || !To->HasAuthority() || !IsGoods(Item))
	{
		return;
	}
	const int32 Whole = FMath::Max(1, Item.Quantity) - GiveToBaskets(To, Item); // G-78: only what finds no room in a basket falls to the ground
	if (Whole <= 0)
	{
		return;
	}
	const int32 Pieces = Whole > MostSingles ? 1 : Whole;
	FInventoryItemData One = Item;
	One.Quantity = Whole / Pieces;
	const bool bIntoHands = OddLocal::HandsFree(To) && !HelpedBy(To) && (bPutToolAway || To->GetEquippedToolSlot() == 0);
	const FRotator Face(0.f, To->GetActorRotation().Yaw, 0.f);
	for (int32 i = 0; i < Pieces; ++i)
	{
		FVector Out;
		const FVector At = BeforeFeet(*To, i, Out);
		ACaveOddity* Piece = PopGoods(To->GetWorld(), One, At, Out * 40.0, &Face);
		if (Piece)
		{
			Piece->SafeSpot = To->GetActorLocation();
			if (i == 0 && bIntoHands)
			{
				Piece->PickUp(To);
			}
		}
	}
}

bool ACaveOddity::AsGoods(FInventoryItemData& Out) const
{
	if (IsGoodsPiece())
	{
		Out = Goods;
		return !IsBasket() || Goods.Quantity > 0;
	}
	if (LootStone > 0)
	{
		Out = FInventoryItemData();
		Out.ItemId = FName(TEXT("Stone"));
		Out.DisplayName = FText::FromString(Info.DisplayName);
		Out.QuotaValue = 1;
		Out.Quantity = LootStone;
		return true;
	}
	const ADailyCave* Cave = LootLuck != NoLuck ? ADailyCave::Get(GetWorld()) : nullptr;
	return Cave && Cave->MakeFind(LootLuck, Out) && IsGoods(Out);
}

int32 ACaveOddity::TakeGoods(int32 Count)
{
	FInventoryItemData Item;
	if (!HasAuthority() || Count <= 0 || !AsGoods(Item))
	{
		return 0;
	}
	const int32 Have = FMath::Max(1, Item.Quantity);
	if (IsBasket())
	{
		// The basket itself stays where it is; what went in last comes out first
		const int32 Out = FMath::Min(Count, Have);
		for (int32 Left = Out; Left > 0 && Inside.Num() > 0;)
		{
			const int32 Now = FMath::Min(Left, Inside.Last().Quantity);
			Left -= Now;
			Inside.Last().Quantity -= Now;
			if (Inside.Last().Quantity <= 0)
			{
				Inside.Pop();
			}
		}
		Goods.Quantity = Have - Out;
		ShowInside();
		LeaveBed(); // what lies on the heap comes down with it
		ForceNetUpdate();
		return Out;
	}
	if (Count >= Have)
	{
		WakeAbove();
		Destroy(); // EndPlay frees the hands
		return Have;
	}
	if (LootStone > 0)
	{
		LootStone = static_cast<uint8>(Have - Count);
		ApplyRow();
	}
	else
	{
		Goods.Quantity = Have - Count;
	}
	ForceNetUpdate();
	return Count;
}

int32 ACaveOddity::DeliverQuota(AGM_PrisonIsland* GM)
{
	FInventoryItemData Item;
	if (!GM || !AsGoods(Item))
	{
		return 0;
	}
	int32 Points = 0;
	do
	{
		// G-118: in a basket every fish counts as much as its own kind does
		const int32 Each = FMath::Max(1, Inside.Num() > 0 ? Inside.Last().QuotaValue : Item.QuotaValue);
		const int32 Wanted = FMath::DivideAndRoundUp(FMath::Max(0, GM->GetRemainingQuota(Item.ItemId)), Each);
		const int32 Given = TakeGoods(Inside.Num() > 0 ? FMath::Min(Wanted, Inside.Last().Quantity) : Wanted) * Each; // can destroy this; then Inside is empty
		if (Given <= 0)
		{
			break;
		}
		GM->AddResourceToQuota(Item.ItemId, Given);
		Points += Given;
	}
	while (Inside.Num() > 0);
	return Points;
}

int32 ACaveOddity::CountGoods(const ACH_Prisoner* Prisoner, FName ItemId, float Reach)
{
	int32 Sum = 0;
	if (Prisoner)
	{
		EachPiece(Prisoner->GetWorld(), [&](ACaveOddity* O)
		{
			FInventoryItemData Item;
			const ACH_Prisoner* Holder = O->GetKeeper();
			if ((Holder ? Holder == Prisoner : Reach > 0.f && FVector::Dist(O->GetActorLocation(), Prisoner->GetActorLocation()) < Reach) && O->AsGoods(Item) && Item.ItemId == ItemId)
			{
				Sum += FMath::Max(1, Item.Quantity);
			}
		});
	}
	return Sum;
}

int32 ACaveOddity::TakeGoodsFrom(ACH_Prisoner* Prisoner, FName ItemId, int32 Count, float Reach)
{
	int32 Taken = 0;
	if (Prisoner && Prisoner->HasAuthority())
	{
		for (const bool bHeld : { true, false }) // what he holds goes first
		{
			EachPiece(Prisoner->GetWorld(), [&](ACaveOddity* O)
			{
				FInventoryItemData Item;
				const ACH_Prisoner* Holder = O->GetKeeper();
				if (Taken < Count && (bHeld ? Holder == Prisoner : !Holder && Reach > 0.f && FVector::Dist(O->GetActorLocation(), Prisoner->GetActorLocation()) < Reach)
					&& O->AsGoods(Item) && Item.ItemId == ItemId)
				{
					Taken += O->TakeGoods(Count - Taken);
				}
			});
		}
	}
	return Taken;
}

void ACaveOddity::GoodsOn(const AActor* Carrier, TArray<ACaveOddity*>& Out)
{
	Out.Reset();
	if (Carrier)
	{
		EachPiece(Carrier->GetWorld(), [&](ACaveOddity* O)
		{
			if (O->GetAttachParentActor() == Carrier)
			{
				Out.Add(O);
			}
		});
	}
}

void ACaveOddity::GoodsNear(const UWorld* World, const FVector& Where, float Reach, TArray<ACaveOddity*>& Out)
{
	Out.Reset();
	EachPiece(World, [&](ACaveOddity* O)
	{
		FInventoryItemData Item;
		if (!O->GetAttachParentActor() && FVector::Dist(O->GetActorLocation(), Where) < Reach && O->AsGoods(Item))
		{
			Out.Add(O);
		}
	});
}

// =====================================================================================================================
// G-78, G-118: the baskets for corn and for fish
// =====================================================================================================================

int32 ACaveOddity::GetBasketMost() const
{
	return IsBasket() ? UCOMP_PrisonerTools::GetBasketHolds(Info.BasketFor, BasketLevel) : 0;
}

void ACaveOddity::RaiseBasket(int32 ToLevel)
{
	if (HasAuthority() && IsBasket() && ToLevel > BasketLevel)
	{
		BasketLevel = static_cast<uint8>(FMath::Min(ToLevel, UCOMP_PrisonerTools::MaxToolLevel));
		ShowBasketLevel();
		ShowInside();
		ForceNetUpdate();
	}
}

void ACaveOddity::ShowBasketLevel()
{
	if (GetNetMode() == NM_DedicatedServer || !IsCornBasket())
	{
		return;
	}
	for (int32 Level = BasketPieces.Num() + 2; Level <= BasketLevel; ++Level)
	{
		UStaticMeshComponent* Piece = NewObject<UStaticMeshComponent>(this, NAME_None, RF_Transient);
		Piece->SetMobility(EComponentMobility::Movable);
		Piece->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Piece->SetCanEverAffectNavigation(false);
		Piece->SetCastShadow(false);
		Piece->SetStaticMesh(AItemUpgradePreviewStage::LoadBasketPiece(Level));
		Piece->SetCullDistance(3500.f);
		Piece->SetupAttachment(Visual); // goes with the basket, in the hands too
		Piece->RegisterComponent();
		BasketPieces.Add(Piece);
	}
}

FName ACaveOddity::BasketRowFor(FName ItemId)
{
	FName Out;
	if (const UDataTable* Rows = ItemId.IsNone() ? nullptr : GetDefault<ACaveOddity>()->Table.Get())
	{
		Rows->ForeachRow<FCaveOddityRow>(TEXT("CaveOddity"), [&Out, ItemId](const FName& Key, const FCaveOddityRow& Row)
		{
			Out = Row.BasketFor == ItemId ? Key : Out;
		});
	}
	return Out;
}

ACaveOddity* ACaveOddity::PopEmptyBasket(UWorld* World, FName For, const FVector& Where, int32 Level)
{
	ACaveOddity* Basket = Make(World, BasketRowFor(For), 0, NoLuck, Where, FVector::ZeroVector);
	if (Basket)
	{
		Basket->ApplyRow(); // its size must be known, begun play or not
		Basket->Goods = FInventoryItemData();
		Basket->Goods.ItemId = For;
		Basket->Goods.DisplayName = FText::FromString(For == FishId ? TEXT("Balık") : TEXT("Mısır"));
		Basket->Goods.QuotaValue = 1;
		Basket->Goods.Quantity = 0;
		Basket->RaiseBasket(Level);
	}
	return Basket;
}

ACaveOddity* ACaveOddity::PopBasket(UWorld* World, int32 Corn, const FVector& Where, int32 Level)
{
	ACaveOddity* Basket = PopEmptyBasket(World, CornId, Where, Level);
	if (Basket && Corn > 0)
	{
		FInventoryItemData Cobs = Basket->Goods;
		Cobs.Quantity = Corn;
		Basket->PutIn(Cobs);
	}
	return Basket;
}

bool ACaveOddity::GiveBasket(ACH_Prisoner* To, FName For, int32 Most)
{
	if (!To || !To->HasAuthority() || !OddLocal::HandsFree(To) || HelpedBy(To))
	{
		return false;
	}
	ACaveOddity* Idle = nullptr;
	EachPiece(To->GetWorld(), [&](ACaveOddity* O)
	{
		Idle = !Idle && O->Info.BasketFor == For && O->GetInside() == 0 && O->Place == EPlace::Resting && !O->GetAttachParentActor() ? O : Idle;
	});
	if (CountBaskets(To->GetWorld(), For) >= Most)
	{
		if (!Idle)
		{
			return false;
		}
		Idle->WakeAbove();
		Idle->Destroy();
	}
	ACaveOddity* Basket = PopEmptyBasket(To->GetWorld(), For, To->GetActorLocation());
	if (Basket)
	{
		Basket->PickUp(To);
	}
	return Basket != nullptr;
}

int32 ACaveOddity::CountBaskets(const UWorld* World, FName For)
{
	int32 Sum = 0;
	EachPiece(World, [&Sum, For](const ACaveOddity* O) { Sum += O->Info.BasketFor == For ? 1 : 0; });
	return Sum;
}

int32 ACaveOddity::PutIn(const FInventoryItemData& Item, bool bAll)
{
	const int32 Brought = FMath::Max(1, Item.Quantity);
	const int32 In = !HasAuthority() || !TakesIn(Item) ? 0 : bAll ? Brought : FMath::Min(Brought, GetBasketRoom());
	if (In > 0)
	{
		if (Inside.Num() > 0 && Inside.Last().DisplayName.EqualTo(Item.DisplayName) && Inside.Last().QuotaValue == Item.QuotaValue && Inside.Last().BaseValue == Item.BaseValue
			&& Inside.Last().Variant == Item.Variant && Inside.Last().WeightKg == Item.WeightKg && Inside.Last().bWeighed == Item.bWeighed)
		{
			Inside.Last().Quantity += In;
		}
		else
		{
			FInventoryItemData& New = Inside.Add_GetRef(Item);
			New.Quantity = In;
			New.SlotIndex = INDEX_NONE;
		}
		Goods.Quantity = GetInside() + In;
		ShowInside();
		Multicast_Fx(ECaveOddityFx::Thud, Centre(), 0.35f);
		ForceNetUpdate();
	}
	return In;
}

int32 ACaveOddity::GiveToBaskets(ACH_Prisoner* To, const FInventoryItemData& Item)
{
	if (!To || !To->HasAuthority() || !IsGoods(Item))
	{
		return 0;
	}
	const FVector Where = To->GetActorLocation();
	TArray<ACaveOddity*> Near;
	EachPiece(To->GetWorld(), [&](ACaveOddity* O)
	{
		const ACH_Prisoner* Holder = O->GetHolder();
		if (O->TakesIn(Item) && O->GetBasketRoom() > 0 && (Holder ? Holder == To : FVector::Dist(O->GetActorLocation(), Where) < O->Info.Range))
		{
			Near.Add(O);
		}
	});
	Near.Sort([&Where](const ACaveOddity& A, const ACaveOddity& B)
	{
		auto Far = [&Where](const ACaveOddity& O) { return O.GetHolder() ? 0.0 : FVector::DistSquared(O.GetActorLocation(), Where) + 1.0; };
		return Far(A) < Far(B);
	});
	FInventoryItemData Rest = Item;
	Rest.Quantity = FMath::Max(1, Item.Quantity);
	int32 In = 0;
	for (ACaveOddity* Basket : Near)
	{
		const int32 Now = Basket->PutIn(Rest);
		In += Now;
		Rest.Quantity -= Now;
		if (Rest.Quantity <= 0)
		{
			break;
		}
	}
	return In;
}

bool ACaveOddity::LandIn(const FVector& From, const FVector& To)
{
	// Generous: the edge of the box is wider by half the piece and a hand's breadth, and higher still, so that a good throw counts
	const double Slack = HalfSize().GetMin() * 0.5 + 8.0;
	const ACH_Prisoner* By = Thrower.Get();
	FInventoryItemData Item;
	if (AsGoods(Item))
	{
		ACaveOddity* Basket = nullptr;
		EachPiece(GetWorld(), [&](ACaveOddity* O)
		{
			if (Basket || O == this || !O->TakesIn(Item) || O->GetBasketRoom() <= 0)
			{
				return;
			}
			// It stands on the ground or on a bed, or a friend holds it out
			const ACH_Prisoner* Holder = O->GetHolder();
			const FTransform At = Holder ? FTransform(FRotator(0.f, Holder->GetActorRotation().Yaw, 0.f), O->Centre()) : FTransform(O->GetActorQuat(), O->GetActorLocation());
			const FVector A = At.InverseTransformPosition(From), B = At.InverseTransformPosition(To);
			const FVector Half = O->HalfSize() + FVector(Slack);
			const FBox Box(-Half, Half + FVector(0.0, 0.0, 10.0));
			Basket = Box.IsInside(B) || FMath::LineBoxIntersection(Box, A, B, B - A) ? O : nullptr;
		});
		if (Basket)
		{
			OddLocal::Tell(By, Basket->IsCornBasket() ? TEXT("Basket! Mısır sepette.") : TEXT("Basket! Balık sepette."), ENotifySeverity::Success);
			TakeGoods(Basket->PutIn(Item)); // can destroy this
			return IsActorBeingDestroyed();
		}
	}
	if (IsLoot() || Goods.ItemId == FName(TEXT("Stone")))
	{
		const ADailyCave* Cave = ADailyCave::Get(GetWorld());
		ACaveHopper* Hopper = Cave ? Cave->GetHopper() : nullptr;
		if (Hopper && Hopper->IsOpen() && Hopper->IsHitBy(From, To, Slack * 0.5) && GoInto(Hopper, const_cast<ACH_Prisoner*>(By))) // can destroy this
		{
			return IsActorBeingDestroyed();
		}
	}
	return false;
}

int32 ACaveOddity::GetHeapShown() const
{
	const int32 Places = HeapPlaces(IsCornBasket());
	const int32 Have = GetInside(), Most = FMath::Max(1, GetBasketMost());
	if (Have <= 0)
	{
		return 0;
	}
	// The first ones are as many as they are; towards the top a small basket fills up faster
	const float Full = FMath::Min(1.f, static_cast<float>(Have) / Most);
	return FMath::Clamp(FMath::Max(FMath::DivideAndRoundUp(Have * Places, FMath::Max(Places, Most)), FMath::RoundToInt(Places * FMath::Pow(Full, 1.5f))), 1, Places);
}

void ACaveOddity::ShowInside()
{
	if (GetNetMode() == NM_DedicatedServer || !IsBasket())
	{
		return;
	}
	const bool bCorn = IsCornBasket();
	const int32 Places = HeapPlaces(bCorn);
	const int32 Shown = GetHeapShown();
	// G-82: the collar of the third level lets the heap stand higher
	const float Lift = GetCobsLift() * Shown / Places;
	// Which kind lies at which place, in the order they went in
	TArray<FName> Kinds;
	for (int32 i = 0; i < Shown; ++i)
	{
		FName Kind = CornId;
		int32 Nth = i * GetInside() / Shown;
		for (int32 k = 0; k < Inside.Num() && !bCorn; ++k)
		{
			if (Nth < Inside[k].Quantity || k == Inside.Num() - 1)
			{
				FInventoryItemData One = Inside[k];
				One.Quantity = 1;
				Kind = GoodsRow(Table, One);
				break;
			}
			Nth -= Inside[k].Quantity;
		}
		Kinds.Add(Kind);
	}
	if (Kinds == ShownInside && FMath::IsNearlyEqual(Lift, ShownLift, 0.01f))
	{
		return;
	}
	ShownInside = Kinds;
	ShownLift = Lift;
	for (const FName Kind : TSet<FName>(Kinds))
	{
		TObjectPtr<UInstancedStaticMeshComponent>& Heap = Heaps.FindOrAdd(Kind);
		if (!Heap)
		{
			const FCaveOddityRow* Row = bCorn || !Table ? nullptr : Table->FindRow<FCaveOddityRow>(Kind, TEXT("CaveOddity"), false);
			Heap = NewObject<UInstancedStaticMeshComponent>(this, NAME_None, RF_Transient);
			Heap->SetMobility(EComponentMobility::Movable);
			Heap->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Heap->SetCanEverAffectNavigation(false);
			Heap->SetStaticMesh(bCorn ? CobMesh.Get() : Row ? Row->Mesh.LoadSynchronous() : nullptr); // the fish are in memory since the first one was caught
			Heap->SetCullDistances(0, 6000);
			Heap->SetupAttachment(Visual); // goes with the basket, in the hands too
			Heap->RegisterComponent();
		}
	}
	// Deeper cobs cannot be seen under so many
	constexpr int32 InSight = 14;
	for (const TPair<FName, TObjectPtr<UInstancedStaticMeshComponent>>& Heap : Heaps)
	{
		const UStaticMesh* Mesh = Heap.Value->GetStaticMesh();
		const FBox Box = Mesh ? Mesh->GetBoundingBox() : FBox(FVector(-1.0), FVector(1.0));
		TArray<FTransform> At;
		for (int32 i = bCorn ? FMath::Max(0, Shown - InSight) : 0; i < Shown; ++i)
		{
			if (Kinds[i] != Heap.Key)
			{
				continue;
			}
			if (bCorn)
			{
				At.Emplace(FQuat(CornBasket::Cobs[i].Rot).GetNormalized(), FVector(CornBasket::Cobs[i].At), FVector(CornBasket::CobScale));
			}
			else
			{
				const FQuat Rot = FQuat(FishBasket::Fish[i].Rot).GetNormalized();
				const double Size = FishBasket::FishLong / FMath::Max(1.0, Box.GetSize().GetMax());
				At.Emplace(Rot, FVector(FishBasket::Fish[i].At) - Rot.RotateVector(Box.GetCenter() * Size), FVector(Size));
			}
		}
		Heap.Value->SetRelativeLocation(FVector(0.0, 0.0, Lift));
		Heap.Value->ClearInstances();
		if (At.Num() > 0)
		{
			Heap.Value->AddInstances(At, false);
		}
	}
}

// =====================================================================================================================
// Lying somewhere
// =====================================================================================================================

UPrimitiveComponent* ACaveOddity::CarrierOf(UPrimitiveComponent* Floor)
{
	if (const ACaveOddity* Below = Floor ? Cast<ACaveOddity>(Floor->GetOwner()) : nullptr)
	{
		Floor = Below->GetHolder() ? nullptr : Cast<UPrimitiveComponent>(Below->Body->GetAttachParent());
	}
	return OddLocal::CarriesThings(Floor) ? Floor : nullptr;
}

void ACaveOddity::WakeAbove() const
{
	if (!HasAuthority() || !GetWorld())
	{
		return;
	}
	const FBox Mine = Body->Bounds.GetBox();
	const FBox Over(Mine.Min, Mine.Max + FVector(0.0, 0.0, 20.0));
	EachPiece(GetWorld(), [&](ACaveOddity* O)
	{
		if (O != this && O->Place == EPlace::Resting && !Cast<ATuktuk>(O->GetAttachParentActor()) && O->GetActorLocation().Z > GetActorLocation().Z && Over.Intersect(O->Body->Bounds.GetBox()))
		{
			O->NextFloorCheck = 0.0;
			O->FloorMissing = 1; // one look is enough
			O->Wake();
		}
	});
}

void ACaveOddity::LeaveBed() const
{
	if (ATuktuk* Tuktuk = HasAuthority() ? Cast<ATuktuk>(GetAttachParentActor()) : nullptr)
	{
		Tuktuk->RestackSoon();
	}
}

void ACaveOddity::StowAt(USceneComponent* Bed, const FTransform& OnBed)
{
	if (!HasAuthority() || !Bed)
	{
		return;
	}
	const FTransform Seen = SeenAt();
	const bool bMoved = Body->GetAttachParent() == Bed;
	if (!bMoved)
	{
		Release();
		Body->SetSimulatePhysics(false);
		Body->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
		AttachToComponent(Bed, FAttachmentTransformRules::KeepWorldTransform);
	}
	Body->SetRelativeLocationAndRotation(OnBed.GetLocation(), OnBed.GetRotation(), false, nullptr, ETeleportType::TeleportPhysics);
	Place = EPlace::Resting;
	StillFor = 0.f;
	FloorMissing = 0;
	CarrierUp = Bed->GetUpVector();
	Glide(Seen, bMoved);
	SetNetUpdateFrequency(Info.Kind == ECaveOddity::Gnome ? 10.f : 2.f);
	Wake();
	ForceNetUpdate();
}

void ACaveOddity::Spill(const FVector& Velocity)
{
	if (HasAuthority() && !GetHolder())
	{
		// G-90: the low edge of a tipped bed reaches into the ground. A piece let go in there falls through it, and would
		// come back where it last lay, far behind: it starts above the ground, and this is where it belongs from now on
		const FVector At = GetActorLocation();
		const double Up = Body->Bounds.BoxExtent.Z + 4.0;
		const FCollisionQueryParams Params(SCENE_QUERY_STAT(GoodsSpill), false, this);
		FHitResult Ground;
		if (GetWorld()->LineTraceSingleByObjectType(Ground, At + FVector(0.0, 0.0, 150.0), At - FVector(0.0, 0.0, 400.0), FCollisionObjectQueryParams(ECC_WorldStatic), Params) && !Ground.bStartPenetrating)
		{
			const FVector Clear = Ground.ImpactPoint + FVector(0.0, 0.0, Up);
			if (!USeaWaterLibrary::IsPointInWater(this, Clear))
			{
				SafeSpot = Clear;
			}
			if (At.Z < Clear.Z)
			{
				DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
				SetActorLocation(Clear, false, nullptr, ETeleportType::TeleportPhysics);
			}
		}
		Loosen(Velocity);
		Body->SetPhysicsAngularVelocityInDegrees(FMath::VRand() * 120.f);
	}
}

void ACaveOddity::LayDown(const FTransform& Where, UPrimitiveComponent* Floor)
{
	if (!HasAuthority())
	{
		return;
	}
	Release();
	SetActorLocationAndRotation(Where.GetLocation(), Where.GetRotation(), false, nullptr, ETeleportType::TeleportPhysics);
	Rest(Floor);
}

bool ACaveOddity::AimedSpot(const ACH_Prisoner* Holder, FTransform& OutAt, UPrimitiveComponent*& OutFloor, bool bAtFeet) const
{
	OutFloor = nullptr;
	const UWorld* World = GetWorld();
	FVector Eye, End;
	Holder->GetInteractionTrace(Eye, End);
	if (bAtFeet)
	{
		// From the middle of his own body, which stands in no wall, straight ahead: the floor under that point
		Eye = Holder->GetActorLocation();
		End = Eye + FRotator(0.f, Holder->GetActorRotation().Yaw, 0.f).Vector() * (60.0 + HalfSize().X);
	}
	FCollisionQueryParams Params(SCENE_QUERY_STAT(GoodsDown), false, this);
	for (TActorIterator<ACharacter> It(World); It; ++It)
	{
		Params.AddIgnoredActor(*It); // nothing is laid down on somebody's head
	}
	const FVector Half = HalfSize();
	const double Out = FVector(Half.X, Half.Y, 0.0).Size();
	FHitResult Aim;
	FVector Point = End;
	const bool bHit = World->LineTraceSingleByChannel(Aim, Eye, End, ECC_WorldStatic, Params);
	if (!bHit || Aim.ImpactNormal.Z < 0.7)
	{
		// Into the air or against a wall: the floor below, as far from the wall as the piece is wide
		Point = bHit ? Aim.ImpactPoint + FVector(Aim.ImpactNormal.X, Aim.ImpactNormal.Y, 0.0).GetSafeNormal() * (Out + 2.0) : End;
		if (!World->LineTraceSingleByChannel(Aim, Point + FVector(0.0, 0.0, 4.0), Point - FVector(0.0, 0.0, 280.0), ECC_WorldStatic, Params) || Aim.ImpactNormal.Z < 0.7)
		{
			return false;
		}
	}
	Point = Aim.ImpactPoint;
	const FVector Up = Aim.ImpactNormal;
	const FVector Ahead = FRotator(0.f, Holder->GetActorRotation().Yaw, 0.f).Vector();
	const FQuat Rot = FRotationMatrix::MakeFromZX(Up, Ahead).ToQuat();
	const FCollisionShape Box = FCollisionShape::MakeBox(Half - FVector(0.6));
	// As low as there is room for it, then down onto whatever lies there
	for (const double Lift : { 1.5, 14.0, 28.0, 45.0, 65.0, 90.0 })
	{
		const FVector From = Point + Up * (Half.Z + Lift);
		if (World->OverlapBlockingTestByChannel(From, Rot, ECC_WorldStatic, Box, Params))
		{
			continue;
		}
		FHitResult Down;
		if (!World->SweepSingleByChannel(Down, From, From - Up * (Lift + 12.0), Rot, ECC_WorldStatic, Box, Params))
		{
			return false;
		}
		OutAt = FTransform(Rot, Down.Location);
		// It only stays there when something is under its middle; else it is let go and falls as it likes
		FHitResult Under;
		if (World->LineTraceSingleByChannel(Under, Down.Location, Down.Location - Up * (Half.Z + 7.0), ECC_WorldStatic, Params))
		{
			OutFloor = Under.GetComponent();
		}
		return true;
	}
	return false;
}

// =====================================================================================================================
// The use key with goods in the hands
// =====================================================================================================================

ACaveOddity::EGoal ACaveOddity::GoalOf(const ACH_Prisoner* Holder, AActor*& OutActor, FVector* OutPoint, FHitResult* OutHit) const
{
	OutActor = nullptr;
	FInventoryItemData Item;
	if (!Holder || (!AsGoods(Item) && !IsBasket()))
	{
		return EGoal::None;
	}
	FVector Eye, End;
	Holder->GetInteractionTrace(Eye, End);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(GoodsGoal), false, Holder);
	Params.AddIgnoredActor(this);
	FHitResult Hit;
	if (!GetWorld()->LineTraceSingleByChannel(Hit, Eye, End, ECC_Visibility, Params))
	{
		return EGoal::None;
	}
	AActor* At = Hit.GetActor();
	OutActor = At;
	if (OutPoint)
	{
		*OutPoint = Hit.ImpactPoint;
	}
	if (OutHit)
	{
		*OutHit = Hit;
	}
	if (const ACaveOddity* Other = Cast<ACaveOddity>(At))
	{
		// G-78: a cob or a fish from the ground into the held basket, a held one into the basket he aims at
		if (IsBasket() ? !Other->IsBasket() && TakesIn(Other->Goods) && !Other->GetAttachParentActor() : Other->TakesIn(Goods) && Other->GetBasketRoom() > 0)
		{
			return EGoal::Fill;
		}
		OutActor = At = Other->GetAttachParentActor(); // on top of a load
	}
	if (IsBasket())
	{
		if (const ACornStalkHarvestActor* Stalk = IsCornBasket() ? Cast<ACornStalkHarvestActor>(At) : nullptr; Stalk && Stalk->bHasRipeCob)
		{
			return EGoal::Fill;
		}
		if (ACaughtSeaActor* Catch = Info.BasketFor == FishId ? FloppingAt(GetWorld(), Hit.ImpactPoint) : nullptr)
		{
			OutActor = Catch;
			return EGoal::Fill;
		}
		if (const AFarmBasketRack* Rack = GetInside() == 0 ? Cast<AFarmBasketRack>(At) : nullptr; Rack && Rack->GetBasketFor() == Info.BasketFor)
		{
			return EGoal::Rack;
		}
	}
	if (At && (At->IsA<AFarmMole>() || At->IsA<AContrabandWeedPickup>() || (Info.BasketFor == FishId && At->IsA<AFishingBobber>()))) // G-158: a fish on a friend's line
	{
		return EGoal::Station; // the thief is caught and the weed picked without putting anything down
	}
	if (Cast<AQuotaDropoffActor>(At))
	{
		return EGoal::QuotaBox;
	}
	if (At && At->IsA<AFishScale>())
	{
		OutActor = At;
		return EGoal::Scale;
	}
	if (At && At->IsA<ABaitGrinder>() && !IsBasket())
	{
		return EGoal::Grinder;
	}
	if (const ATuktuk* Tuktuk = Cast<ATuktuk>(At))
	{
		return Tuktuk->IsBedAt(Hit.ImpactPoint) ? EGoal::Bed : EGoal::None;
	}
	static const FName Wood(TEXT("Wood")), Ore(TEXT("IronOre")), Fat(TEXT("Tallow")), Metal(TEXT("MetalSupport"));
	bool bTakes = At && Item.ItemId == Ore && At->IsA<ASmeltingFurnace>();
	if (const AVoxelMineGrid* Grid = Cast<AVoxelMineGrid>(At); Grid && (Item.ItemId == Wood || Item.ItemId == Fat || Item.ItemId == Metal))
	{
		bTakes = Grid->IsGhostSupportComponent(Hit.GetComponent());
	}
	if (At && Item.ItemId == Wood)
	{
		const ATunnelMine* Tunnels = Cast<ATunnelMine>(At);
		const ADailyLabyrinthMine* Maze = Cast<ADailyLabyrinthMine>(At);
		bTakes |= At->IsA<AMineShaftFloorModule>() || (Tunnels && !Tunnels->GetDynamicInteractPrompt(Hit.GetComponent()).IsEmpty())
			|| (Maze && !Maze->GetDynamicInteractPrompt(Hit.GetComponent()).IsEmpty());
	}
	return bTakes ? EGoal::Station : EGoal::None;
}

FText ACaveOddity::GoodsPrompt(const ACH_Prisoner* Holder) const
{
	AActor* Goal = nullptr;
	const FString Name = Upper(GetFindName());
	switch (GoalOf(Holder, Goal))
	{
	case EGoal::Station:
		return FText::GetEmpty(); // its own line is shown
	case EGoal::Fill:
	{
		const ACaveOddity* Basket = IsBasket() ? this : CastChecked<ACaveOddity>(Goal);
		if (Basket->GetBasketRoom() == 0)
		{
			return FText::FromString(FString::Printf(TEXT("SEPET DOLU (%d/%d): KOTA KUTUSUNA GÖTÜR"), Basket->GetInside(), Basket->GetBasketMost()));
		}
		const TCHAR* What = Goal->IsA<ACornStalkHarvestActor>() ? TEXT("[E] TUT VE ÇEK") : Basket->IsCornBasket() ? TEXT("[E] MISIRI SEPETE KOY") : TEXT("[E] BALIĞI SEPETE KOY");
		return FText::FromString(FString::Printf(TEXT("%s   SEPET (%d/%d)"), What, Basket->GetInside(), Basket->GetBasketMost()));
	}
	case EGoal::Rack:
		return RYUseKeys::Line(ERYUse::Hold, TEXT("BOŞ SEPETİ YERİNE KOY"));
	case EGoal::QuotaBox:
		return FText::FromString(IsBasket() && GetInside() == 0 ? FString(TEXT("[E] GÜNLÜK KOTAYI TESLİM ET")) : FString::Printf(TEXT("[E] KOTAYA VER: %s"), *Name));
	case EGoal::Bed:
	{
		const ATuktuk* Tuktuk = CastChecked<ATuktuk>(Goal);
		return RYUseKeys::Line(IsBasket() ? ERYUse::Hold : ERYUse::Take, FString::Printf(TEXT("KASAYA KOY: %s   (%d/%d)"), *Name, Tuktuk->CountLoad(), Tuktuk->Settings().Capacity) + ATuktuk::GateHint(Holder));
	}
	case EGoal::Scale:
		return CastChecked<AFishScale>(Goal)->GetPiece() ? INVTEXT("TARTI DOLU: ÖNCE ÜSTÜNDEKİNİ AL") : RYUseKeys::Line(IsBasket() ? ERYUse::Hold : ERYUse::Take, TEXT("TARTIYA KOY: ") + Name);
	case EGoal::Grinder:
		return CastChecked<ABaitGrinder>(Goal)->PromptFor(Goods, Name);
	default:
		return RYUseKeys::Line(IsBasket() ? ERYUse::Hold : ERYUse::Take, FString::Printf(TEXT("BIRAK: %s%s%s"), *Name, FitsBack() && !OnBackOf(Holder) ? TEXT("   [SOL TIK] BALIĞI KES   [SAĞ TIK] SIRTINA AS")
			: IsWholeFish() ? TEXT("   [SOL TIK] BALIĞI KES")
			: IsBasket() && GetBasketRoom() == 0 ? TEXT("   SEPET DOLU: KOTA KUTUSUNA GÖTÜR") : TEXT(""), Info.BasketFor == FishId && GetInside() > 0 ? TEXT("   [SOL TIK] BİR BALIK ÇIKAR") : TEXT("")));
	}
}

bool ACaveOddity::UseGoods(ACH_Prisoner* Holder)
{
	AActor* Goal = nullptr;
	FVector Point = FVector::ZeroVector;
	switch (GoalOf(Holder, Goal, &Point))
	{
	case EGoal::Station:
		return false;
	case EGoal::Fill:
		if (IsBasket() && GetBasketRoom() == 0)
		{
			OddLocal::Tell(Holder, TEXT("Sepet dolu! Önce kota kutusunda boşalt."), ENotifySeverity::Warning);
			return true;
		}
		if (ACaveOddity* Other = Cast<ACaveOddity>(Goal))
		{
			ACaveOddity* Basket = IsBasket() ? this : Other;
			ACaveOddity* Piece = IsBasket() ? Other : this;
			Piece->TakeGoods(Basket->PutIn(Piece->Goods)); // can destroy this
			return true;
		}
		IInteractableInterface::Execute_Interact(Goal, Holder->GetController()); // the stalk and the living fish give what they have through GiveGoods
		return true;
	case EGoal::Rack:
	case EGoal::QuotaBox:
		IInteractableInterface::Execute_Interact(Goal, Holder->GetController()); // can destroy this
		return true;
	case EGoal::Bed:
	{
		ATuktuk* Tuktuk = CastChecked<ATuktuk>(Goal);
		if (!Tuktuk->HasRoom())
		{
			OddLocal::Tell(Holder, TEXT("Kasa dolu! Yükü kota kutusuna götür."), ENotifySeverity::Warning);
			return true;
		}
		if (Tuktuk->Stow(this, Tuktuk->IsInside(Point) ? &Point : nullptr)) // as near as it is tidy to where he aims; at the boards: from the front on
		{
			Multicast_Fx(ECaveOddityFx::Thud, GetActorLocation(), 0.5f);
		}
		else
		{
			OddLocal::Tell(Holder, TEXT("Kasada buna yer yok."), ENotifySeverity::Warning);
		}
		return true;
	}
	case EGoal::Scale:
		if (CastChecked<AFishScale>(Goal)->LayOn(this, Holder))
		{
			Multicast_Fx(ECaveOddityFx::Thud, GetActorLocation(), 0.4f);
		}
		else
		{
			OddLocal::Tell(Holder, TEXT("Tartı dolu! Önce üstündekini al."), ENotifySeverity::Warning);
		}
		return true;
	case EGoal::Grinder:
		CastChecked<ABaitGrinder>(Goal)->ThrowIn(this, Holder); // can destroy this
		return true;
	default:
		break;
	}
	PutDown();
	return true;
}

void ACaveOddity::TakeOneOut(ACH_Prisoner* Holder)
{
	if (Inside.Num() == 0)
	{
		return;
	}
	FInventoryItemData One = Inside.Last();
	One.Quantity = 1;
	if (TakeGoods(1) > 0)
	{
		FVector Out;
		const FVector At = BeforeFeet(*Holder, 0, Out);
		const FRotator Face(0.f, Holder->GetActorRotation().Yaw, 0.f);
		if (ACaveOddity* Piece = PopGoods(GetWorld(), One, At, Out * 40.0, &Face))
		{
			Piece->SafeSpot = Holder->GetActorLocation();
		}
	}
}

void ACaveOddity::GutFish(ACH_Prisoner* Holder)
{
	if (Info.BasketFor == FishId)
	{
		TakeOneOut(Holder);
	}
	else if (IsWholeFish())
	{
		const FInventoryItemData Fish = Goods;
		if (!AFishSurgery::CanBegin(Holder))
		{
			OddLocal::Tell(Holder, AFishSurgery::WhyNot(), ENotifySeverity::Warning); // G-177: not without a word
		}
		else if (TakeGoods(1) > 0) // can destroy this
		{
			AFishSurgery::BeginWithFish(Holder, Fish);
		}
	}
}

bool ACaveOddity::IsTooBig(const FInventoryItemData& Item)
{
	const FSeaCatchRow* Fish = FRYSeaCatch::Of(Item);
	return Fish && Fish->bTooBigForBasket;
}

float ACaveOddity::GetKg() const
{
	if (!IsGoodsPiece())
	{
		return Info.MassKg;
	}
	if (!IsBasket())
	{
		return FMath::Max(1, Goods.Quantity) * (Goods.WeightKg > 0.f ? Goods.WeightKg : Info.MassKg);
	}
	float Sum = 3.f; // the basket itself
	for (const FInventoryItemData& One : Inside)
	{
		Sum += FMath::Max(1, One.Quantity) * (One.WeightKg > 0.f ? One.WeightKg : IsCornBasket() ? 0.4f : 1.5f);
	}
	return Sum;
}

void ACaveOddity::NoteWeighed()
{
	if (HasAuthority() && IsWholeFish() && !Goods.bWeighed && Goods.WeightKg > 0.f)
	{
		Goods.bWeighed = true;
		ForceNetUpdate();
	}
}

// =====================================================================================================================
// G-103: the drop key, and bought tools on the ground
// =====================================================================================================================

bool* ACaveOddity::ToolFlag(const ACH_Prisoner* Prisoner, int32 Slot)
{
	UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
	if (Stash)
	{
		switch (Slot)
		{
		case UCOMP_SoilVacuum::ToolSlot: return &Stash->bHasSoilVacuum;
		case UCOMP_ChainSaw::ToolSlot:   return &Stash->bHasChainSaw;
		case UCOMP_FishingNet::ToolSlot: return &Stash->bHasFishingNet;
		default: break;
		}
	}
	return nullptr;
}

bool ACaveOddity::OwnsTool(const ACH_Prisoner* Prisoner, int32 Slot)
{
	const bool* Flag = ToolFlag(Prisoner, Slot);
	return Flag && *Flag;
}

FName ACaveOddity::ToolRow(int32 Slot)
{
	FName Out;
	if (const UDataTable* Rows = Slot > 0 ? GetDefault<ACaveOddity>()->Table.Get() : nullptr)
	{
		Rows->ForeachRow<FCaveOddityRow>(TEXT("CaveOddity"), [&Out, Slot](const FName& Key, const FCaveOddityRow& Row)
		{
			Out = Row.ToolSlot == Slot ? Key : Out;
		});
	}
	return Out;
}

FString ACaveOddity::GetToolName(int32 Slot)
{
	const UDataTable* Rows = GetDefault<ACaveOddity>()->Table.Get();
	const FCaveOddityRow* Row = Rows ? Rows->FindRow<FCaveOddityRow>(ToolRow(Slot), TEXT("CaveOddity"), false) : nullptr;
	return Row ? Row->DisplayName : FString();
}

bool ACaveOddity::DropTool(ACH_Prisoner* From, int32 Slot)
{
	bool* Flag = ToolFlag(From, Slot);
	const FName Row = ToolRow(Slot);
	if (!Flag || !*Flag || !From->HasAuthority() || Row.IsNone())
	{
		return false;
	}
	// First it is gone from his hand and his belt, then it lies there: never both
	*Flag = false;
	From->GetToolsComponent()->Server_EquipToolSlot(0);
	ACaveOddity* Tool = Make(From->GetWorld(), Row, 0, NoLuck, From->GetActorLocation(), FVector::ZeroVector);
	if (!Tool)
	{
		*Flag = true;
		return false;
	}
	Tool->ApplyRow(); // its size must be known, begun play or not
	Tool->SafeSpot = From->GetActorLocation(); // the caller has seen that he stands on dry ground
	Tool->PutDown(From, true);
	return true;
}

void ACaveOddity::TakeTool(ACH_Prisoner* Who)
{
	// Who, how far, how often: Interact. One flag for one tool: whoever has this kind already leaves it lying
	bool* Flag = ToolFlag(Who, Info.ToolSlot);
	if (!HasAuthority() || !Flag || IsActorBeingDestroyed())
	{
		return;
	}
	if (*Flag)
	{
		OddLocal::Tell(Who, FString::Printf(TEXT("Sende zaten var: %s"), *GetFindName()), ENotifySeverity::Warning);
		return;
	}
	const int32 Slot = Info.ToolSlot;
	WakeAbove();
	Destroy();
	*Flag = true;
	Who->GetToolsComponent()->Server_EquipToolSlot(Slot);
}

bool ACaveOddity::HandleDrop(ACH_Prisoner* Prisoner)
{
	// Who, how far, how often: UCOMP_PrisonerCarry::Server_DropHeld; only what is in his own hands
	if (!Prisoner || !Prisoner->HasAuthority())
	{
		return false;
	}
	if (ACaveOddity* O = CarriedBy(Prisoner))
	{
		O->LetGo(Prisoner);
		return true;
	}
	if (ACaveOddity* O = HelpedBy(Prisoner))
	{
		O->Helper = nullptr;
		O->ForceNetUpdate();
		return true;
	}
	return false;
}

FBox ACaveOddity::MeshBox(const UStaticMesh* Mesh) const
{
	FBox Box = Mesh->GetBoundingBox();
	if (const UStaticMesh* Second = Info.SecondMesh.IsNull() ? nullptr : Info.SecondMesh.LoadSynchronous()) // small, and in memory since somebody bought it
	{
		Box += Second->GetBoundingBox();
	}
	return Box;
}

void ACaveOddity::ShowSecondMesh()
{
	if (Info.SecondMesh.IsNull() || GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	if (!SecondVisual)
	{
		SecondVisual = NewObject<UStaticMeshComponent>(this, NAME_None, RF_Transient);
		SecondVisual->SetMobility(EComponentMobility::Movable);
		SecondVisual->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		SecondVisual->SetCanEverAffectNavigation(false);
		SecondVisual->SetupAttachment(Visual);
		SecondVisual->RegisterComponent();
	}
	SecondVisual->SetStaticMesh(Info.SecondMesh.LoadSynchronous());
	SecondVisual->SetCullDistance(9000.f);
}

// =====================================================================================================================
// Saves
// =====================================================================================================================

void ACaveOddity::SaveGoods(const UWorld* World, TArray<FRYSavedGoods>& Out)
{
	Out.Reset();
	const ADailyCave* Cave = ADailyCave::Get(World);
	EachPiece(World, [&](ACaveOddity* O)
	{
		if (O->bSunk)
		{
			return; // G-236
		}
		FRYSavedGoods Saved;
		Saved.bBasket = O->IsBasket(); // an empty one too
		Saved.BasketLevel = O->BasketLevel;
		Saved.Inside = O->Inside; // G-118
		Saved.ToolSlot = static_cast<uint8>(O->GetToolSlot()); // G-103
		const bool bFind = !O->AsGoods(Saved.Item) && !Saved.bBasket && !O->IsTool();
		const bool bInMine = (O->IsLoot() || bFind) && Cave && Cave->IsInCave(O->GetActorLocation(), true);
		if (O->IsJunk() || (bInMine && !O->GetKeeper()))
		{
			return; // what lies in the mine goes with the old tunnels
		}
		if (bFind)
		{
			Saved.FindRow = O->RowName; // G-175
			Saved.FindLuck = O->LootLuck;
			Saved.FindWear = O->Wear;
		}
		const ATuktuk* Tuktuk = Cast<ATuktuk>(O->GetAttachParentActor());
		Saved.bOnTuktuk = Tuktuk != nullptr;
		Saved.At = Tuktuk ? O->GetActorTransform().GetRelativeTransform(Tuktuk->GetBed()->GetComponentTransform())
			: FTransform(O->GetActorQuat(), O->GetKeeper() || O->Place == EPlace::Loose ? O->SafeSpot : O->GetActorLocation());
		if (O->GetKeeper() && (bInMine || bFind))
		{
			Saved.At.SetLocation(bInMine ? Cave->GetHallWakeLocation() : O->GetKeeper()->GetActorLocation()); // G-175: not where he found it
		}
		Saved.At.SetScale3D(FVector::OneVector);
		Out.Add(Saved);
	});
	// G-175: a fish that is no goods at the moment. It lies there as goods afterwards
	auto AddFish = [&Out](const FInventoryItemData& Fish, const FVector& Where)
	{
		FRYSavedGoods& Saved = Out.AddDefaulted_GetRef();
		Saved.Item = Fish;
		Saved.At = FTransform(Where);
	};
	for (TActorIterator<AFishSurgery> It(World); It; ++It)
	{
		FInventoryItemData Fish;
		if (It->GetLeftFish(Fish))
		{
			AddFish(Fish, It->GetActorLocation() + FVector(0.0, 0.0, 6.0));
		}
	}
	for (TActorIterator<ACH_Prisoner> It(World); It; ++It)
	{
		if (const ACaughtSeaActor* Held = It->GetHeldFloppingFish(); IsValid(Held) && Held->IsLivingFish())
		{
			AddFish(FRYSeaCatch::FishItem(Held->GetCatchType(), Held->GetWeightKg()), It->GetActorLocation());
		}
	}
}

void ACaveOddity::LoadGoods(UWorld* World, const TArray<FRYSavedGoods>& In)
{
	ATuktuk* Tuktuk = nullptr;
	for (TActorIterator<ATuktuk> It(World); It; ++It)
	{
		Tuktuk = *It;
	}
	auto Basket = [World](const FRYSavedGoods& Saved, const FVector& Where)
	{
		ACaveOddity* Out = PopEmptyBasket(World, Saved.Item.ItemId == FishId ? FishId : CornId, Where, Saved.BasketLevel);
		if (Out && Saved.Inside.Num() == 0 && Saved.Item.Quantity > 0)
		{
			Out->PutIn(Saved.Item, true); // from before G-118. It may hold more than such a basket takes today
		}
		for (const FInventoryItemData& One : Saved.Inside)
		{
			if (Out)
			{
				Out->PutIn(One, true);
			}
		}
		return Out;
	};
	TArray<TPair<ACaveOddity*, FTransform>> OnBed;
	for (const FRYSavedGoods& Saved : In)
	{
		UPrimitiveComponent* Bed = Saved.bOnTuktuk && Tuktuk ? Tuktuk->GetBed() : nullptr;
		const FTransform At = Bed ? Saved.At * FTransform(Bed->GetComponentQuat(), Bed->GetComponentLocation()) : Saved.At;
		if (ACaveOddity* Piece = Saved.ToolSlot > 0 ? Make(World, ToolRow(Saved.ToolSlot), 0, NoLuck, At.GetLocation(), FVector::ZeroVector)
			: !Saved.FindRow.IsNone() ? Make(World, Saved.FindRow, 0, Saved.FindLuck, At.GetLocation(), FVector::ZeroVector)
			: Saved.bBasket ? Basket(Saved, At.GetLocation()) : PopGoods(World, Saved.Item, At.GetLocation(), FVector::ZeroVector))
		{
			Piece->SafeSpot = At.GetLocation();
			if (Saved.FindWear > 0)
			{
				Piece->SetWear(Saved.FindWear);
			}
			if (Bed)
			{
				OnBed.Emplace(Piece, Saved.At);
			}
			else
			{
				Piece->LayDown(At, nullptr);
			}
		}
	}
	if (Tuktuk && OnBed.Num() > 0)
	{
		Tuktuk->StowSaved(OnBed);
	}
}
