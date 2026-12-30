// Rocket Yard — G-237: what stands over the key: the name of the thing he looks at. Most prompt lines say it behind a colon ("AL: ELMAS") and
// RYKeyMarks::Read takes it from there; here are the ones whose line only says what to do ("[E] Aletlerini Geliştir"). One list, in one file.

#include "UI/RYKeyMark.h"
#include "Activities/ArmWrestleTable.h"
#include "Activities/BlackjackTable.h"
#include "Activities/DiceDealer.h"
#include "Activities/DormFixture.h"
#include "Activities/GymStation.h"
#include "Activities/OkeyTable.h"
#include "Activities/PistiTable.h"
#include "Activities/PrizeWheel.h"
#include "Activities/RouletteTable.h"
#include "Activities/SlotMachine.h"
#include "Activities/SolitaryCell.h"
#include "Activities/WashedBarrel.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/BlackMarketShipBase.h"
#include "AI_And_Events/DormBridgeGate.h"
#include "AI_And_Events/DormEscapePoster.h"
#include "AI_And_Events/XRayFuseBox.h"
#include "Components/PrimitiveComponent.h"
#include "Engine/HitResult.h"
#include "Escape/RocketChair.h"
#include "Escape/RocketDelivery.h"
#include "Escape/RocketLaunchButton.h"
#include "Player/CashPickupActor.h"
#include "Props/GymWeight.h"
#include "Sports/SportsScoreboard.h"
#include "UI/RYScrapStyle.h"
#include "WorkStations/BrakeCart.h"
#include "WorkStations/CaughtSeaActor.h"
#include "WorkStations/ChoppableTree.h"
#include "WorkStations/DormRadioActor.h"
#include "WorkStations/FarmBasketRack.h"
#include "WorkStations/FarmCropPlot.h"
#include "WorkStations/FishingBobber.h"
#include "WorkStations/QuotaDropoffActor.h"
#include "WorkStations/SeaShark.h"
#include "Activities/DartBoard.h"
#include "Activities/Instrument.h"
#include "Activities/ShipSeats.h"
#include "WorkStations/ToolBench.h"
#include "WorkStations/Tuktuk.h"

namespace KeyNames
{
	/** Things of one kind that all are called the same; the first class that fits counts, so a child stands before its parent */
	struct FKind
	{
		const UClass* Class;
		const TCHAR* Name;
	};
	const TArray<FKind>& Kinds()
	{
		static const TArray<FKind> List = {
			{ ADartBoard::StaticClass(), TEXT("Dart Tahtası") },
			{ AOkeyTable::StaticClass(), TEXT("Okey Masası") },
			{ APistiTable::StaticClass(), TEXT("Kart Masası") },
			{ AArmWrestleTable::StaticClass(), TEXT("Bilek Güreşi") },
			{ ADiceDealer::StaticClass(), TEXT("Zar Masası") },
			{ ABlackjackTable::StaticClass(), TEXT("Blackjack") },
			{ ARouletteTable::StaticClass(), TEXT("Rulet") },
			{ APrizeWheel::StaticClass(), TEXT("Çarkıfelek") },
			{ ASlotMachine::StaticClass(), TEXT("Slot Makinesi") },
			{ ASolitaryCell::StaticClass(), TEXT("Hücre Kilidi") },
			{ AWashedBarrel::StaticClass(), TEXT("Fıçı") },
			{ AAI_GuardPatrol::StaticClass(), TEXT("Gardiyan") },
			{ ABlackMarketShipBase::StaticClass(), TEXT("Kara Borsa") },
			{ ADormBridgeGate::StaticClass(), TEXT("Köprü Kapısı") },
			{ ADormWallSheet::StaticClass(), TEXT("Sac") },
			{ ADormEscapePoster::StaticClass(), TEXT("Poster") },
			{ AXRayFuseBox::StaticClass(), TEXT("Sigorta Kutusu") },
			{ ARocketChair::StaticClass(), TEXT("Sandalye") },
			{ ARocketDelivery::StaticClass(), TEXT("Yük") },
			{ ARocketLaunchButton::StaticClass(), TEXT("Kalkış Düğmesi") },
			{ ACashPickupActor::StaticClass(), TEXT("Para") },
			{ ASportsScoreboard::StaticClass(), TEXT("Maç") },
			{ ACaveHopper::StaticClass(), TEXT("Hazne") },
			{ ABrakeCart::StaticClass(), TEXT("Vagon") },
			{ ATuktuk::StaticClass(), TEXT("Tuktuk") },
			{ ADormRadioActor::StaticClass(), TEXT("Radyo") },
			{ AFishBasketRack::StaticClass(), TEXT("Balık Sepeti") },
			{ AFarmBasketRack::StaticClass(), TEXT("Mısır Sepeti") },
			{ AFarmMole::StaticClass(), TEXT("Köstebek") },
			{ AFishingBobber::StaticClass(), TEXT("Balık") },
			{ AQuotaDropoffActor::StaticClass(), TEXT("Kota Kutusu") },
			{ ASeaShark::StaticClass(), TEXT("Köpekbalığı") },
			{ AToolBench::StaticClass(), TEXT("Alet Tezgahı") },
		};
		return List;
	}

	/** In the mines one actor holds many things: the line says which part this is */
	FString InMine(const FString& Line)
	{
		static const TPair<const TCHAR*, const TCHAR*> Words[] = {
			{ TEXT("ASANSÖR"), TEXT("Asansör") }, { TEXT("SANDIĞI"), TEXT("Sandık") }, { TEXT("VAGONU"), TEXT("Vagon") },
			{ TEXT("AŞAĞI İN"), TEXT("Asansör") }, { TEXT("YUKARI ÇIK"), TEXT("Asansör") }, { TEXT("KAT YUKARI"), TEXT("Asansör") }, { TEXT("KAT AŞAĞI"), TEXT("Asansör") },
		};
		const FString Said = RYScrap::Upper(Line);
		for (const TPair<const TCHAR*, const TCHAR*>& Word : Words)
		{
			if (Said.Contains(Word.Key))
			{
				return Word.Value;
			}
		}
		return FString();
	}
}

FString RYKeyMarks::NameOf(const FHitResult& Hit, const FString& Line)
{
	const AActor* Thing = Hit.GetActor();
	if (!Thing || Line.IsEmpty())
	{
		return FString();
	}
	if (const ADormFixture* Fixture = Cast<ADormFixture>(Thing))
	{
		switch (Fixture->GetType())
		{
		case EDormFixture::Bed:    return TEXT("Yatak");
		case EDormFixture::Toilet: return TEXT("Tuvalet");
		case EDormFixture::Sink:   return TEXT("Musluk");
		case EDormFixture::Lamp:   return TEXT("Lamba");
		case EDormFixture::Paper:  return TEXT("Tuvalet Kağıdı");
		default:                   return FString();
		}
	}
	if (const ARYInstrument* Instrument = Cast<ARYInstrument>(Thing))
	{
		return Instrument->GetKind() == ERYInstrument::Piano ? TEXT("Piyano") : TEXT("Bağlama");
	}
	if (const AShipSeats* Seats = Cast<AShipSeats>(Thing))
	{
		return IInteractableInterface::Execute_GetUseKind(Seats, nullptr, Hit) == ERYUse::Ride ? TEXT("Koltuk") : TEXT("Dürbün");
	}
	if (const AGymStation* Station = Cast<AGymStation>(Thing))
	{
		return Station->GetType() == EGymStationType::PullUp ? TEXT("Barfiks Barı") : Station->GetType() == EGymStationType::Dips ? TEXT("Paralel Bar") : TEXT("Sehpa");
	}
	if (const AGymWeight* Weight = Cast<AGymWeight>(Thing))
	{
		return Weight->IsDumbbell() ? TEXT("Dambıl") : TEXT("Ağırlık");
	}
	if (const ACaughtSeaActor* Fish = Cast<ACaughtSeaActor>(Thing))
	{
		return Fish->IsMole() ? FString(TEXT("Köstebek")) : ACaughtSeaActor::FishItem(Fish->CatchType, Fish->WeightKg).DisplayName.ToString();
	}
	// what the line says behind its colon is more exact ("TARTIYA KOY: LEVREK")
	for (const FRYKeyPart& Part : Read(Line))
	{
		if (!Part.Name.IsEmpty())
		{
			return FString();
		}
	}
	for (const KeyNames::FKind& Kind : KeyNames::Kinds())
	{
		if (Thing->IsA(Kind.Class))
		{
			return Kind.Name;
		}
	}
	return KeyNames::InMine(Line);
}
