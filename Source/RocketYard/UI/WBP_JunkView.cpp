#include "UI/WBP_JunkView.h"

#include "Blueprint/WidgetTree.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/Image.h"
#include "Engine/Texture2D.h"
#include "Misc/PackageName.h"

namespace
{
	struct FJunkLayer
	{
		const TCHAR* Picture;
		/** Per second: how fast it comes and goes */
		float In;
		float Out;
		/** Pulled down over the eyes and up again, not faded */
		bool bPulled;
	};
	const FJunkLayer JunkLayers[] = {
		{ TEXT("T_View_Soot"), 12.f, 0.7f, false },
		{ TEXT("T_View_Undies"), 6.f, 6.f, true },
		{ TEXT("T_View_Helmet"), 6.f, 6.f, true } };
}

TSharedRef<SWidget> UWBP_JunkView::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		BuildLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_JunkView::BuildLayout()
{
	static_assert(UE_ARRAY_COUNT(JunkLayers) == NumLayers);
	SetVisibility(ESlateVisibility::HitTestInvisible);
	UCanvasPanel* Canvas = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("JunkView_Canvas"));
	WidgetTree->RootWidget = Canvas;
	Layers.Reset();
	for (int32 i = 0; i < NumLayers; ++i)
	{
		UImage* Img = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass());
		const FString Path = FString::Printf(TEXT("/Game/UI/Junk/%s"), JunkLayers[i].Picture);
		UTexture2D* Picture = FPackageName::DoesPackageExist(Path) ? LoadObject<UTexture2D>(nullptr, *FString::Printf(TEXT("%s.%s"), *Path, JunkLayers[i].Picture)) : nullptr;
		if (Picture)
		{
			Img->SetBrushFromTexture(Picture);
		}
		else
		{
			Img->SetColorAndOpacity(FLinearColor::Transparent); // not imported yet
		}
		Img->SetVisibility(ESlateVisibility::Collapsed);
		if (UCanvasPanelSlot* S = Canvas->AddChildToCanvas(Img))
		{
			S->SetAnchors(FAnchors(0.f, 0.f, 1.f, 1.f));
			S->SetOffsets(FMargin(0.f));
			S->SetZOrder(i);
		}
		Layers.Add(Img);
	}
}

void UWBP_JunkView::Show(bool bUndies, bool bHelmet, bool bSoot)
{
	Wanted[0] = bSoot;
	Wanted[1] = bUndies;
	Wanted[2] = bHelmet;
	if (bUndies || bHelmet || bSoot)
	{
		SetVisibility(ESlateVisibility::HitTestInvisible); // it hid itself (NativeTick) and does not tick then
	}
}

void UWBP_JunkView::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);
	bool bAny = false;
	const float High = static_cast<float>(MyGeometry.GetLocalSize().Y);
	for (int32 i = 0; i < NumLayers && i < Layers.Num(); ++i)
	{
		const FJunkLayer& Kind = JunkLayers[i];
		There[i] = FMath::FInterpConstantTo(There[i], Wanted[i] ? 1.f : 0.f, InDeltaTime, Wanted[i] ? Kind.In : Kind.Out);
		const bool bSeen = There[i] > 0.f;
		bAny |= bSeen || Wanted[i];
		UImage* Img = Layers[i];
		const ESlateVisibility Want = bSeen ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed;
		if (Img->GetVisibility() != Want)
		{
			Img->SetVisibility(Want);
		}
		if (bSeen && Kind.bPulled)
		{
			Img->SetRenderTranslation(FVector2D(0.0, -High * FMath::Square(1.f - There[i])));
		}
		else if (bSeen)
		{
			Img->SetRenderOpacity(There[i]);
		}
	}
	if (!bAny)
	{
		SetVisibility(ESlateVisibility::Collapsed);
	}
}
