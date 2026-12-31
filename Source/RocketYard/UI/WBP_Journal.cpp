#include "UI/WBP_Journal.h"

#include "Blueprint/WidgetTree.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/Image.h"
#include "Components/TextBlock.h"
#include "Core/RYEconomy.h"
#include "Core/RYKeys.h"
#include "Core/RocketYardTypes.h"
#include "Engine/DataTable.h"
#include "Engine/Texture2D.h"
#include "EngineUtils.h"
#include "Escape/RocketSiteBase.h"
#include "InputCoreTypes.h"
#include "Tactile/RYTactileFX.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/RocketYardUIBuilder.h"

namespace
{
	/** The open book on the screen (T_Journal_Open, 2048 x 1400) and where one writes in it */
	const FVector2D Book(1300.0, 889.0);
	constexpr float PageWide = 490.f, LeftPage = 78.f, RightPage = 732.f, PageTop = 58.f, PageHigh = 770.f;
	const FLinearColor Pen = FLinearColor::FromSRGBColor(FColor(38, 42, 78)), RedPen = FLinearColor::FromSRGBColor(FColor(158, 38, 24)), GreenPen = FLinearColor::FromSRGBColor(FColor(36, 98, 44));

	/** One of the drawings of the workshop's walls (draw_workshop_sheets_g267.py: SHEETS), stuck on a page */
	struct FStuck
	{
		FBox2D Cut = FBox2D(ForceInit);
		float High = 0.f, Turn = 0.f;
	};

	struct FPage
	{
		const TCHAR* Title;
		FString Text;
		FStuck Picture;
		/** The parts of the rocket from this one on are listed here; 0 = none */
		int32 Parts = 0;
	};

	FStuck Stuck(double X, double Y, double W, double H, float High, float Turn)
	{
		return { FBox2D(FVector2D(X, Y) / 2048.0, FVector2D(X + W, Y + H) / 2048.0), High, Turn };
	}

	/** The chair's price stands in the black market's table */
	int32 ChairPrice()
	{
		const UDataTable* Table = LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/DT_BlackMarket.DT_BlackMarket"));
		const FBlackMarketItemRow* Row = Table ? Table->FindRow<FBlackMarketItemRow>(FName(TEXT("RocketChair")), TEXT("Journal"), false) : nullptr;
		return Row ? Row->CoinPrice : 0;
	}

	TArray<FPage> WriteAll()
	{
		const FRYEconomyRow& E = FRYEconomyRow::Get();
		const int32 N = E.FirstBoatNight, Step = FMath::Max(1, E.MarketEveryNights);
		TArray<FPage> All;
		All.Add({ TEXT("roketi nasıl yapcaz"),
			FString::Printf(TEXT("volkanın içinde yarım kalmış bi roket var. bu odanın arkasındaki tünel oraya çıkıyo. adadan çıkış o.\n\n%d parçası eksik. sırası hep aynı:\n\n1. para bul\n2. gece kaçakçıdan parça iste\n3. ertesi gece helikopter getirir\n4. rokete taşı, tak\n5. herkese bi sandalye bağla\n6. bin, düğmeye bas, uç"), ARocketSiteBase::PartCount), {}, 0 });
		All.Add({ TEXT(""), FString(), Stuck(4, 4, 760, 1180, 740.f, 1.2f), 0 });

		All.Add({ TEXT("para nereden"),
			FString::Printf(TEXT("kota: bi mal dolunca herkesin cebine $%d. hepsi dolarsa gece $%d daha.\n\nmaden: elmas, zümrüt, altın, gümüş. taş da para, vagona doldur.\n\ntarla: mısırların arasındaki otlar.\n\nbalık: ağır balığın karnına bak, inci ya da taş yutmuş olabilir.\n\nkıymetli ne varsa kaçak sayılıyo. akşam köprüdeki xrayden gizli geçir, yoksa alırlar."), E.QuotaGoodPay, E.QuotaNightPay), {}, 0 });
		All.Add({ TEXT("kime satcaz"),
			FString::Printf(TEXT("%d. geceden itibaren iskeleye tekneler geliyo. en iyi parayı verenler:\n\nmafya: elmas, altın, altın saat\ndansöz: zümrüt, yakut, inci, gümüş, kolye\nhippi: şifalı bitki, adaçayı, tütün, rom\n\nhemen satma, pazarlık et. anlaşınca para cebine mi kasaya mı diye sorar. roket için kasaya de."), N), Stuck(772, 4, 1270, 900, 250.f, -1.3f), 0 });

		All.Add({ TEXT("parça nereden"),
			FString::Printf(TEXT("parçaları sadece kaçakçı satıyo. gemisi %d. gece, %d. gece, %d. gece... böyle gelir.\n\nparası ortak kasadan çıkar, cepten değil. kasada yoksa kaçakçının yanında cebindekini kasaya koyabilirsin.\n\nbi gecede en çok %d parça verir. o yüzden kasayı onun geldiği geceye yetiştir."), N, N + Step, N + 2 * Step, E.PartsPerNight), Stuck(4, 1760, 760, 284, 150.f, -1.f), 0 });
		All.Add({ TEXT("parça gelince"),
			TEXT("ertesi gece helikopter volkanın ağzından indirir. ağını aç, parçaları tek tek rokete taşı.\n\nyüksekte takılanlar için yapı iskelesine çık.\n\nyerine koyunca takma işi başlar, her parçanınki başka.\n\nüçer üçer takılır: ilk üçü bitmeden dördüncü olmaz."), Stuck(4, 1192, 760, 560, 270.f, 1.4f), 0 });

		All.Add({ TEXT("12 parça"), FString(), {}, 1 });
		All.Add({ TEXT(""), FString(), {}, 7 });

		All.Add({ TEXT("sandalye"),
			FString::Printf(TEXT("sandalyesi olmayan kalır. kaç kişiyseniz o kadar lazım, en çok %d tane.\n\nonu da kaçakçı satıyo, tanesi $%d, kasadan.\n\nrokete taşı, içeride boş yere [E] ile bağla. bağlı sandalyeye [F] ile oturulur."), ARocketSiteBase::MaxSeats, ChairPrice()), Stuck(1300, 1818, 360, 226, 270.f, -1.2f), 0 });
		All.Add({ TEXT("kalkış"),
			TEXT("bütün parçalar takılı olsun.\n\nherkes otursun, biri kumanda masasındaki kırmızı düğmeye bassın. geri sayım başlar, basan da koşup otursun.\n\nmotor yanınca oturmayan burada kalır. kimseyi unutmayın."), Stuck(772, 912, 1270, 560, 200.f, 1.f), 0 });
		return All;
	}

	ARocketSiteBase* FindSite(const UWorld* World)
	{
		if (World)
		{
			for (TActorIterator<ARocketSiteBase> It(World); It; ++It)
			{
				return *It;
			}
		}
		return nullptr;
	}
}

int32 UWBP_Journal::CountSpreads() { return WriteAll().Num() / 2; }

FString UWBP_Journal::TitleOf(int32 Page)
{
	const TArray<FPage> All = WriteAll();
	return All.IsValidIndex(Page) ? FString(All[Page].Title) : FString();
}

FString UWBP_Journal::TextOf(int32 Page)
{
	const TArray<FPage> All = WriteAll();
	return All.IsValidIndex(Page) ? All[Page].Text : FString();
}

TSharedRef<SWidget> UWBP_Journal::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		UCanvasPanel* Root = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("Root"));
		WidgetTree->RootWidget = Root;
		const FAnchors Middle(0.5f, 0.5f);
		const auto Put = [Root](UWidget* Thing, const FAnchors& At, const FVector2D& Align, const FVector2D& Place, const FVector2D& Size)
		{
			UCanvasPanelSlot* S = Root->AddChildToCanvas(Thing);
			S->SetAnchors(At);
			S->SetAlignment(Align);
			S->SetPosition(Place);
			S->SetSize(Size);
		};
		UImage* Dim = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("Dim"));
		Dim->SetColorAndOpacity(FLinearColor(0.f, 0.f, 0.f, 0.55f));
		Put(Dim, FAnchors(0.f, 0.f, 1.f, 1.f), FVector2D::ZeroVector, FVector2D::ZeroVector, FVector2D::ZeroVector);

		UImage* Paper = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("Book"));
		if (UTexture2D* Tex = LoadObject<UTexture2D>(nullptr, TEXT("/Game/Art/Props/Letter/T_Journal_Open.T_Journal_Open")))
		{
			Paper->SetBrushFromTexture(Tex);
		}
		Put(Paper, Middle, FVector2D(0.5, 0.5), FVector2D(0.0, -30.0), Book);
		Ink = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("Ink"));
		Put(Ink, Middle, FVector2D(0.5, 0.5), FVector2D(0.0, -30.0), Book);

		const auto Hint = [this, &Put, &Middle](const TCHAR* Name, const FString& Words, double X)
		{
			UTextBlock* T = FRocketYardUIBuilder::MakeText(WidgetTree, Name, Words, 16, RYStyle::TextMain);
			T->SetJustification(ETextJustify::Center);
			Put(T, Middle, FVector2D(0.5, 0.0), FVector2D(X, 428.0), FVector2D(300.0, 32.0));
			return T;
		};
		Txt_Back = Hint(TEXT("Txt_Back"), TEXT("[A] Önceki sayfa"), -285.0);
		Hint(TEXT("Txt_Close"), TEXT("[E] Kapat"), 0.0);
		Txt_On = Hint(TEXT("Txt_On"), TEXT("[D] Sonraki sayfa"), 285.0);
		Write();
	}
	return Super::RebuildWidget();
}

void UWBP_Journal::Write()
{
	Ink->ClearChildren();
	WritePage(Spread * 2, LeftPage);
	WritePage(Spread * 2 + 1, RightPage);
	Txt_Back->SetRenderOpacity(Spread > 0 ? 1.f : 0.25f);
	Txt_On->SetRenderOpacity(Spread < CountSpreads() - 1 ? 1.f : 0.25f);
}

namespace
{
	UTextBlock* Hand(UWidgetTree* Tree, UCanvasPanel* On, const FString& Words, int32 Size, const FLinearColor& Ink, const FVector2D& At, const FVector2D& Area)
	{
		UTextBlock* T = FRocketYardUIBuilder::MakeText(Tree, NAME_None, Words, Size, Ink);
		FSlateFontInfo Font = T->GetFont();
		Font.SkewAmount = 0.22f; // written by hand
		T->SetFont(Font);
		T->SetShadowOffset(FVector2D::ZeroVector);
		T->SetLineHeightPercentage(1.08f);
		T->SetAutoWrapText(true);
		UCanvasPanelSlot* S = On->AddChildToCanvas(T);
		S->SetPosition(At);
		S->SetSize(Area);
		return T;
	}
}

void UWBP_Journal::WritePage(int32 Page, float Left)
{
	const TArray<FPage> All = WriteAll();
	if (!All.IsValidIndex(Page))
	{
		return;
	}
	const FPage& Now = All[Page];
	float Top = PageTop;
	if (*Now.Title)
	{
		Hand(WidgetTree, Ink, Now.Title, 27, RedPen, FVector2D(Left, Top), FVector2D(PageWide, 44.0));
		Top += 58.f;
	}
	if (!Now.Text.IsEmpty())
	{
		Hand(WidgetTree, Ink, Now.Text, 18, Pen, FVector2D(Left, Top), FVector2D(PageWide, PageTop + PageHigh - Top));
	}
	if (Now.Parts > 0)
	{
		WriteParts(Now.Parts, Left, *Now.Title ? Top : Top + 58.f);
	}
	if (Now.Picture.High > 0.f)
	{
		UTexture2D* Sheets = LoadObject<UTexture2D>(nullptr, TEXT("/Game/Art/MainIsland/Mine/Textures/T_Mine_WorkshopSheets_BC.T_Mine_WorkshopSheets_BC"));
		if (Sheets)
		{
			Sheets->SetForceMipLevelsToBeResident(120.f); // sharp at once: on the walls it is far away
		}
		const FVector2D Cut = Now.Picture.Cut.GetSize();
		double High = Now.Picture.High, Wide = High * Cut.X / Cut.Y;
		if (Wide > PageWide)
		{
			High *= PageWide / Wide;
			Wide = PageWide;
		}
		const FVector2D At(Left + (PageWide - Wide) / 2.0, PageTop + PageHigh - High); // on the foot of the page
		for (const bool bShade : { true, false })
		{
			UImage* Picture = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass());
			if (bShade)
			{
				Picture->SetColorAndOpacity(FLinearColor(0.f, 0.f, 0.f, 0.28f));
			}
			else if (Sheets)
			{
				FSlateBrush Brush;
				Brush.SetResourceObject(Sheets);
				Brush.SetUVRegion(Now.Picture.Cut);
				Brush.ImageSize = FVector2D(Wide, High);
				Picture->SetBrush(Brush);
			}
			Picture->SetRenderTransformAngle(Now.Picture.Turn);
			UCanvasPanelSlot* S = Ink->AddChildToCanvas(Picture);
			S->SetPosition(bShade ? At + FVector2D(4.0, 5.0) : At);
			S->SetSize(FVector2D(Wide, High));
		}
	}
}

void UWBP_Journal::WriteParts(int32 First, float Left, float Top)
{
	const ARocketSiteBase* Site = FindSite(GetWorld());
	for (int32 i = 0; i < 6; ++i)
	{
		const int32 Number = First + i;
		const FName Part = ARocketSiteBase::GetPartAt(Number);
		const float Y = Top + i * 104.f;
		const bool bOn = Site && Site->HasPart(Number);
		Hand(WidgetTree, Ink, FString::Printf(TEXT("%d. %s"), Number, *ARocketSiteBase::GetPartLabel(Part)), 20, Pen, FVector2D(Left, Y), FVector2D(PageWide - 96.0, 34.0));
		UTextBlock* Price = Hand(WidgetTree, Ink, FString::Printf(TEXT("$%d"), ARocketSiteBase::GetPartPrice(this, Part)), 20, Pen, FVector2D(Left + PageWide - 96.0, Y), FVector2D(96.0, 34.0));
		Price->SetJustification(ETextJustify::Right);
		const TCHAR* State = bOn ? TEXT("takıldı") : Site && Site->HasPartReady(Part) ? TEXT("geldi, rokete taşı ve tak") : Site && Site->IsPartOrdered(Part) ? TEXT("yolda, helikopterle geliyo") : TEXT("eksik, kaçakçıdan alınacak");
		Hand(WidgetTree, Ink, State, 16, bOn ? GreenPen : RedPen, FVector2D(Left + 30.0, Y + 32.0), FVector2D(PageWide - 30.0, 28.0));
		if (bOn)
		{
			// Struck through by hand, as on any list
			UImage* Stroke = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass());
			Stroke->SetColorAndOpacity(GreenPen);
			Stroke->SetRenderTransformAngle(i % 2 ? 0.5f : -0.6f);
			UCanvasPanelSlot* S = Ink->AddChildToCanvas(Stroke);
			S->SetPosition(FVector2D(Left - 4.0, Y + 14.0));
			S->SetSize(FVector2D(PageWide - 100.0, 2.5));
		}
	}
}

void UWBP_Journal::NativeConstruct()
{
	Super::NativeConstruct();
	SetIsFocusable(true);
}

void UWBP_Journal::Turn(int32 By)
{
	const int32 To = FMath::Clamp(Spread + By, 0, CountSpreads() - 1);
	if (To != Spread)
	{
		Spread = To;
		Write();
		const APawn* Reader = GetOwningPlayerPawn();
		URYTactileFX::Sound(this, URYTactileFX::FindSound(TEXT("/Game/Audio/Dorm/SFX_Dorm_PaperRoll.SFX_Dorm_PaperRoll")), ERYProcSfx::Click, Reader ? Reader->GetActorLocation() : FVector::ZeroVector, 0.45f, 1.25f);
	}
}

FReply UWBP_Journal::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	const FKey Key = RYKeys::Meant(InKeyEvent.GetKey());
	if (Key == EKeys::A || InKeyEvent.GetKey() == EKeys::Left)
	{
		Turn(-1);
		return FReply::Handled();
	}
	if (Key == EKeys::D || InKeyEvent.GetKey() == EKeys::Right)
	{
		Turn(1);
		return FReply::Handled();
	}
	if ((Key == EKeys::E || Key == EKeys::Escape) && !InKeyEvent.IsRepeat())
	{
		CloseWindow(ERYWindowCloseReason::Escape);
		return FReply::Handled();
	}
	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

FReply UWBP_Journal::NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	// The right page turns on, the left one back
	Turn(InGeometry.AbsoluteToLocal(InMouseEvent.GetScreenSpacePosition()).X > InGeometry.GetLocalSize().X / 2.0 ? 1 : -1);
	return FReply::Handled();
}

FReply UWBP_Journal::NativeOnMouseWheel(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	Turn(InMouseEvent.GetWheelDelta() < 0.f ? 1 : -1);
	return FReply::Handled();
}

void UWBP_Journal::CloseWindow(ERYWindowCloseReason Reason)
{
	if (!bClosed)
	{
		bClosed = true;
		RemoveFromParent();
		APC_PrisonerController_K2::ReleaseWindow(GetOwningPlayer<APC_PrisonerController>(), this);
	}
}
